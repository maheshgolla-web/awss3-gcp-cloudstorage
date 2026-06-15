"""
sprint3_mapping.py — Map each S3 bucket to its GCS equivalent.

Exports:
    generate_mapping(metadata) → list[dict]
"""

from config import STORAGE_CLASS_MAP

# Common GCS bucket locations (multi-region, dual-region, and popular regions)
GCS_LOCATIONS = [
    ("US",            "Multi-region — United States"),
    ("EU",            "Multi-region — European Union"),
    ("ASIA",          "Multi-region — Asia"),
    ("us-central1",   "Region — Iowa, USA"),
    ("us-east1",      "Region — South Carolina, USA"),
    ("us-east4",      "Region — Northern Virginia, USA"),
    ("us-west1",      "Region — Oregon, USA"),
    ("europe-west1",  "Region — Belgium"),
    ("europe-west2",  "Region — London, UK"),
    ("asia-south1",   "Region — Mumbai, India"),
    ("asia-southeast1","Region — Singapore"),
    ("asia-northeast1","Region — Tokyo, Japan"),
]


def _select_gcp_region() -> str:
    """
    Prompts the user to choose the GCP location where new GCS
    buckets should be created. Returns the location string
    (e.g. "US", "asia-south1").
    """
    print("\n" + "─" * 60)
    print("  Select the GCP region/location for the new GCS buckets:")
    print("─" * 60)

    col = 0
    for i, (code, label) in enumerate(GCS_LOCATIONS, start=1):
        print(f"  [{i:>2}]  {code:<16} {label:<28}", end="")
        col += 1
        if col == 2:
            print()
            col = 0
    if col:
        print()

    print("─" * 60)
    default_idx = 1  # "US"
    while True:
        raw = input(f"  Select location number (default: {default_idx} = US) : ").strip()
        if not raw:
            chosen = GCS_LOCATIONS[default_idx - 1][0]
            print(f"  Using default location: {chosen}")
            return chosen
        if raw.isdigit() and 1 <= int(raw) <= len(GCS_LOCATIONS):
            chosen = GCS_LOCATIONS[int(raw) - 1][0]
            print(f"  Selected location: {chosen}")
            return chosen
        print(f"  ⚠️  Enter a number between 1 and {len(GCS_LOCATIONS)}.\n")


def generate_mapping(metadata: list[dict]) -> list[dict]:
    """
    Maps each S3 bucket + storage class to a GCS equivalent.
    Asks the user once for the target GCP region, applied to all buckets.

    Returns:
        [
          {
            "source_bucket": "app-prod",
            "target_bucket": "app-prod",
            "aws_class":     "STANDARD",
            "gcp_class":     "STANDARD",
            "region":        "us-central1",
            "source_region": "us-east-1"
          },
          ...
        ]
    """
    print("\n🗺️  Sprint 3 — Mapping AWS → GCP...")

    gcp_region = _select_gcp_region()

    mappings = []
    for m in metadata:
        gcp_class = STORAGE_CLASS_MAP.get(m["storage_class"], "STANDARD")
        entry = {
            "source_bucket": m["bucket_name"],
            "target_bucket": m["bucket_name"],
            "aws_class":     m["storage_class"],
            "gcp_class":     gcp_class,
            "region":        gcp_region,
            "source_region": m["region"],
        }
        mappings.append(entry)
        print(f"  {m['bucket_name']:30s}  "
              f"S3 {m['storage_class']:22s} → GCS {gcp_class}  "
              f"({gcp_region})")

    return mappings
