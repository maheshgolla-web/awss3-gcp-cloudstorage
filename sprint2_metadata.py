"""
sprint2_metadata.py — Collect metadata for each S3 bucket.

Exports:
    get_bucket_metadata(s3_client, buckets) → list[dict]
"""

from utils import fmt_bytes


def get_bucket_metadata(s3_client, buckets: list[dict]) -> list[dict]:
    """
    For each bucket fetches: region, size, object count,
    versioning, encryption, and storage class.

    Returns:
        [
          {
            "bucket_name": "app-prod",
            "region": "us-east-1",
            "size": "1.2TB",
            "size_bytes": 1319413932032,
            "objects": 3500000,
            "versioning": True,
            "encryption": "AES256",
            "storage_class": "STANDARD"
          },
          ...
        ]
    """
    print("\n🔍 Sprint 2 — Collecting Bucket Metadata...")
    results = []

    for b in buckets:
        name = b["bucket_name"]
        print(f"  Scanning {name} ...", end="", flush=True)

        # Region
        try:
            loc    = s3_client.get_bucket_location(Bucket=name)
            region = loc.get("LocationConstraint") or "us-east-1"
        except Exception:
            region = "unknown"

        # Versioning
        try:
            v          = s3_client.get_bucket_versioning(Bucket=name)
            versioning = v.get("Status") == "Enabled"
        except Exception:
            versioning = False

        # Encryption
        try:
            enc        = s3_client.get_bucket_encryption(Bucket=name)
            rules      = enc["ServerSideEncryptionConfiguration"]["Rules"]
            encryption = rules[0]["ApplyServerSideEncryptionByDefault"]["SSEAlgorithm"]
        except Exception:
            encryption = "NONE"

        # Object count + size
        total_objects = 0
        total_bytes   = 0
        storage_class = "STANDARD"
        try:
            paginator = s3_client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=name):
                for obj in page.get("Contents", []):
                    total_objects += 1
                    total_bytes   += obj.get("Size", 0)
                    if total_objects == 1:
                        storage_class = obj.get("StorageClass", "STANDARD")
        except Exception:
            pass

        record = {
            "bucket_name":   name,
            "region":        region,
            "size":          fmt_bytes(total_bytes),
            "size_bytes":    total_bytes,
            "objects":       total_objects,
            "versioning":    versioning,
            "encryption":    encryption,
            "storage_class": storage_class,
        }
        results.append(record)
        print(f"\r  ✓ {name:30s} {record['size']:>10}  "
              f"{total_objects:>8,} objects  "
              f"versioning={'Yes' if versioning else 'No '}  "
              f"class={storage_class}")

    return results
