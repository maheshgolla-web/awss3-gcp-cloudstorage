"""
sprint3_mapping.py — Map each S3 bucket to its GCS equivalent.

Exports:
    generate_mapping(metadata) → list[dict]
"""

from config import STORAGE_CLASS_MAP


def generate_mapping(metadata: list[dict]) -> list[dict]:
    """
    Maps each S3 bucket + storage class to a GCS equivalent.

    Returns:
        [
          {
            "source_bucket": "app-prod",
            "target_bucket": "app-prod",
            "aws_class":     "STANDARD",
            "gcp_class":     "STANDARD",
            "region":        "US",
            "source_region": "us-east-1"
          },
          ...
        ]
    """
    print("\n🗺️  Sprint 3 — Mapping AWS → GCP...")
    mappings = []

    for m in metadata:
        gcp_class = STORAGE_CLASS_MAP.get(m["storage_class"], "STANDARD")
        entry = {
            "source_bucket": m["bucket_name"],
            "target_bucket": m["bucket_name"],
            "aws_class":     m["storage_class"],
            "gcp_class":     gcp_class,
            "region":        "US",
            "source_region": m["region"],
        }
        mappings.append(entry)
        print(f"  {m['bucket_name']:30s}  "
              f"S3 {m['storage_class']:22s} → GCS {gcp_class}")

    return mappings
