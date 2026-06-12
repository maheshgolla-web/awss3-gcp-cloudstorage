"""
sprint7_validate.py — Validate migration by comparing S3 vs GCS.

Exports:
    validate_migration(gcs_client, metadata) → list[dict]
"""

from utils import fmt_bytes


def validate_migration(gcs_client, metadata: list[dict]) -> list[dict]:
    """
    Compares object count and total size between S3 (source)
    and GCS (target) for each bucket.

    Returns:
        [
          {
            "bucket": "app-prod",
            "source_objects": 2,
            "target_objects": 2,
            "source_size": 328040,
            "target_size": 328040,
            "objects_match": True,
            "size_match": True,
            "status": "SUCCESS"
          },
          ...
        ]
    """
    print("\n✅ Sprint 7 — Validating Migration...")
    results = []

    for m in metadata:
        src_name = m["bucket_name"]
        src_obj  = m["objects"]
        src_size = m["size_bytes"]

        # Count what actually landed in GCS
        try:
            gcs_blobs = list(gcs_client.list_blobs(src_name))
            dst_obj   = len(gcs_blobs)
            dst_size  = sum(b.size for b in gcs_blobs)
        except Exception as e:
            print(f"  ⚠️  Could not read GCS bucket {src_name}: {e}")
            dst_obj = dst_size = 0

        objects_match = src_obj  == dst_obj
        size_match    = src_size == dst_size
        passed        = objects_match and size_match

        result = {
            "bucket":         src_name,
            "source_objects": src_obj,
            "target_objects": dst_obj,
            "source_size":    src_size,
            "target_size":    dst_size,
            "objects_match":  objects_match,
            "size_match":     size_match,
            "status":         "SUCCESS" if passed else "FAILED",
        }
        results.append(result)

        icon = "✓" if passed else "✗"
        print(f"  {icon} {src_name}")
        print(f"      Objects : S3={src_obj}   GCS={dst_obj}   "
              f"match={'✓' if objects_match else '✗'}")
        print(f"      Size    : S3={fmt_bytes(src_size)}  GCS={fmt_bytes(dst_size)}  "
              f"match={'✓' if size_match else '✗'}")
        print(f"      Status  : {result['status']}")

    return results
