"""
sprint6_progress.py — Track migration progress by comparing S3 vs GCS counts.

Exports:
    get_migration_status(s3_client, gcs_client, jobs, metadata) → list[dict]
"""

from utils import fmt_bytes


def get_migration_status(
    s3_client,
    gcs_client,
    jobs:     list[dict],
    metadata: list[dict],
) -> list[dict]:
    """
    Counts objects currently in each GCS bucket and compares
    against the original S3 object count to compute progress %.

    Returns:
        [
          {
            "job_id": "JOB-1234",
            "source_bucket": "app-prod",
            "target_bucket": "app-prod",
            "objects_in_s3": 2,
            "objects_in_gcs": 2,
            "progress_pct": 100,
            "bytes_copied_fmt": "320.4KB",
            "bytes_total_fmt": "320.4KB",
            "status": "COMPLETED"
          },
          ...
        ]
    """
    print("\n📊 Sprint 6 — Verifying Migration Progress...")
    meta_map = {m["bucket_name"]: m for m in metadata}
    statuses = []

    for job in jobs:
        src  = job["source_bucket"]
        dst  = job["target_bucket"]
        meta = meta_map.get(src, {})

        total_objects = meta.get("objects", 0)
        total_bytes   = meta.get("size_bytes", 1)

        # Count what's actually in GCS right now
        try:
            gcs_objects  = list(gcs_client.list_blobs(dst))
            copied_count = len(gcs_objects)
            copied_bytes = sum(b.size for b in gcs_objects)
        except Exception:
            copied_count = job.get("copied_objects", 0)
            copied_bytes = job.get("copied_bytes", 0)

        pct = (
            min(int(copied_count / total_objects * 100), 100)
            if total_objects > 0 else 100
        )

        status = {
            "job_id":           job["job_id"],
            "source_bucket":    src,
            "target_bucket":    dst,
            "objects_in_s3":    total_objects,
            "objects_in_gcs":   copied_count,
            "progress_pct":     pct,
            "bytes_copied_fmt": fmt_bytes(copied_bytes),
            "bytes_total_fmt":  fmt_bytes(total_bytes),
            "status":           "COMPLETED" if pct == 100 else "PARTIAL",
        }
        statuses.append(status)

        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        print(f"  {src}")
        print(f"    [{bar}] {pct}%")
        print(f"    S3  : {total_objects} objects  {fmt_bytes(total_bytes)}")
        print(f"    GCS : {copied_count} objects  {fmt_bytes(copied_bytes)}")

    return statuses
