"""
sprint5_migrate.py — Copy all objects from S3 to GCS.

Handles files of any size:
  - Small files  (< 100MB) — direct stream via upload_from_file()
  - Large files  (≥ 100MB) — GCS resumable upload in 256MB chunks
  - Parallel workers copy MAX_WORKERS objects simultaneously
  - Retry with exponential back-off on transient errors
  - Skips objects already copied with matching size (no re-upload)
"""

import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from utils import fmt_bytes

# ── Tuning knobs ──────────────────────────────────────────────
MAX_WORKERS       = 16          # parallel threads per bucket
MAX_RETRIES       = 3           # attempts before giving up
RETRY_BASE        = 2.0         # back-off base in seconds (2s, 4s, 8s)
LARGE_FILE_BYTES  = 100 * 1024 * 1024     # 100 MB — threshold for resumable upload
CHUNK_SIZE        = 256 * 1024 * 1024     # 256 MB chunks (must be multiple of 256KB)
# ─────────────────────────────────────────────────────────────

_print_lock = threading.Lock()

def _log(msg: str):
    with _print_lock:
        print(msg)


def _get_existing_blobs(gcs_client, bucket_name: str) -> dict:
    """
    Returns {blob_name: size_in_bytes} for all objects currently
    in the destination GCS bucket. Used to skip unchanged objects.
    """
    existing = {}
    try:
        for blob in gcs_client.list_blobs(bucket_name):
            existing[blob.name] = blob.size
    except Exception:
        pass
    return existing


def _upload_large(blob, s3_client, src_bucket: str, key: str, size: int):
    """
    Resumable chunked upload for files >= 100MB.

    Pulls 256MB chunks from S3 one at a time and feeds them into
    a GCS resumable upload session — memory usage stays at ~256MB
    regardless of file size (20GB, 200GB, anything).
    """
    uploaded = 0

    with blob.open("wb", chunk_size=CHUNK_SIZE) as gcs_stream:
        # Stream S3 object in CHUNK_SIZE pieces
        s3_obj = s3_client.get_object(Bucket=src_bucket, Key=key)
        body   = s3_obj["Body"]

        while True:
            chunk = body.read(CHUNK_SIZE)
            if not chunk:
                break
            gcs_stream.write(chunk)
            uploaded += len(chunk)
            pct = int(uploaded / size * 100)
            _log(f"      ↑ {key}  {fmt_bytes(uploaded)} / {fmt_bytes(size)}  ({pct}%)")


def _copy_object(s3_client, gcs_bucket, src_bucket, key, size):
    """
    Copies one object with retry logic.
    Automatically uses resumable upload for files >= 100MB.
    """
    PERMANENT_ERRORS = ("AccessDenied", "NoSuchKey", "403", "404")

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            blob = gcs_bucket.blob(key)

            if size >= LARGE_FILE_BYTES:
                # Large file — resumable chunked upload
                _log(f"    ⬆️   {key}  ({fmt_bytes(size)})  — resumable upload")
                _upload_large(blob, s3_client, src_bucket, key, size)
            else:
                # Small file — direct stream
                s3_obj = s3_client.get_object(Bucket=src_bucket, Key=key)
                blob.upload_from_file(s3_obj["Body"])

            _log(f"    ✅  {key}  ({fmt_bytes(size)})")
            return True, size

        except Exception as e:
            err = str(e)
            if any(p in err for p in PERMANENT_ERRORS):
                _log(f"    ❌  {key}  — permanent error: {err}")
                return False, 0
            if attempt < MAX_RETRIES:
                wait = RETRY_BASE ** attempt
                _log(f"    ⚠️   {key}  — attempt {attempt}/{MAX_RETRIES} failed, "
                     f"retrying in {wait:.0f}s: {err}")
                time.sleep(wait)
            else:
                _log(f"    ❌  {key}  — failed after {MAX_RETRIES} attempts: {err}")
                return False, 0

    return False, 0


def _migrate_bucket(s3_client, gcs_client, mapping):
    src    = mapping["source_bucket"]
    dst    = mapping["target_bucket"]
    job_id = f"JOB-{random.randint(1000, 9999)}"
    print(f"\n  [{job_id}]  {src}  →  {dst}  (workers={MAX_WORKERS})")

    started_at = datetime.utcnow().isoformat() + "Z"
    gcs_bucket = gcs_client.bucket(dst)

    # Collect all objects
    objects = []
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=src):
            for obj in page.get("Contents", []):
                objects.append((obj["Key"], obj.get("Size", 0)))
    except Exception as e:
        print(f"  ❌  Could not list objects in {src}: {e}")
        return {
            "job_id": job_id, "source_bucket": src, "target_bucket": dst,
            "copied_objects": 0, "failed_objects": 0, "skipped_objects": 0,
            "copied_bytes": 0, "copied_fmt": "0B", "status": "FAILED",
            "started_at": started_at,
            "finished_at": datetime.utcnow().isoformat() + "Z",
        }

    total = len(objects)

    # ── Check what's already in GCS and skip unchanged objects ──
    print(f"  🔎  Checking existing objects in {dst}...")
    existing = _get_existing_blobs(gcs_client, dst)

    to_copy = []
    skipped_objects = 0
    skipped_bytes   = 0

    for key, size in objects:
        if key in existing and existing[key] == size:
            skipped_objects += 1
            skipped_bytes   += size
        else:
            to_copy.append((key, size))

    if skipped_objects:
        print(f"  ⏭️   Skipping {skipped_objects} object(s) already copied "
              f"and unchanged ({fmt_bytes(skipped_bytes)})")

    copied_objects = 0
    failed_objects = 0
    copied_bytes   = 0

    if not to_copy:
        print(f"  ✅  Nothing to copy — all {total} object(s) already up to date.")
    else:
        # Separate large and small files for logging clarity
        large = [(k, s) for k, s in to_copy if s >= LARGE_FILE_BYTES]
        small = [(k, s) for k, s in to_copy if s <  LARGE_FILE_BYTES]
        if large:
            print(f"  ℹ️   {len(large)} large file(s) (≥100MB) will use resumable upload")
            print(f"  ℹ️   {len(small)} small file(s) will use direct stream")

        # Large files first — single-threaded to avoid saturating memory
        for key, size in large:
            success, nbytes = _copy_object(s3_client, gcs_bucket, src, key, size)
            if success:
                copied_objects += 1
                copied_bytes   += nbytes
            else:
                failed_objects += 1

        # Small files — parallel
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {
                pool.submit(_copy_object, s3_client, gcs_bucket, src, key, size): (key, size)
                for key, size in small
            }
            for future in as_completed(futures):
                success, nbytes = future.result()
                if success:
                    copied_objects += 1
                    copied_bytes   += nbytes
                else:
                    failed_objects += 1

                done    = copied_objects + failed_objects
                pending = len(to_copy)
                if done % max(1, pending // 4) == 0 or done == pending:
                    pct = int(done / pending * 100) if pending else 100
                    _log(f"  [{job_id}]  progress: {done}/{pending}  ({pct}%)")

    status = "COMPLETED" if failed_objects == 0 else "PARTIAL"
    print(f"  [{job_id}]  Copied: {copied_objects}  "
          f"Skipped: {skipped_objects}  "
          f"Failed: {failed_objects}  "
          f"{fmt_bytes(copied_bytes)}  STATUS: {status}")

    return {
        "job_id":          job_id,
        "source_bucket":   src,
        "target_bucket":   dst,
        "copied_objects":  copied_objects,
        "skipped_objects": skipped_objects,
        "failed_objects":  failed_objects,
        "copied_bytes":    copied_bytes,
        "copied_fmt":      fmt_bytes(copied_bytes),
        "status":          status,
        "started_at":      started_at,
        "finished_at":     datetime.utcnow().isoformat() + "Z",
    }


def start_migration(s3_client, gcs_client, mappings):
    print(f"\n🚀 Sprint 5 — Starting Migration (S3 → GCS)  "
          f"[{MAX_WORKERS} workers, {MAX_RETRIES} retries, "
          f"chunk={fmt_bytes(CHUNK_SIZE)}]...")
    return [_migrate_bucket(s3_client, gcs_client, m) for m in mappings]
