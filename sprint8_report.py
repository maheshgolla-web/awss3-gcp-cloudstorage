"""
sprint8_report.py — Generate all migration reports and artifacts.

Exports:
    generate_report(buckets, metadata, mappings, validation, tf_path) → dict
"""

import json
import os
from datetime import datetime

from config import DOWNLOADS_PATH


def generate_report(
    buckets:    list[dict],
    metadata:   list[dict],
    mappings:   list[dict],
    validation: list[dict],
    tf_path:    str,
) -> dict:
    """
    Writes all output files to Downloads\\artifacts\\ and
    prints a final summary.

    Output files:
        inventory.json         — bucket details + object counts
        mapping.json           — AWS → GCP storage class mapping
        validation_report.json — S3 vs GCS comparison per bucket
        migration_summary.json — overall stats and status
        storage.tf             — Terraform (already written by Sprint 4)

    Returns a dict of { label: filepath }.
    """
    print("\n📝 Sprint 8 — Generating Reports...")
    output_dir = os.path.join(DOWNLOADS_PATH, "artifacts")
    os.makedirs(output_dir, exist_ok=True)

    summary = {
        "generated_at":   datetime.utcnow().isoformat() + "Z",
        "total_buckets":  len(buckets),
        "total_objects":  sum(m["objects"]    for m in metadata),
        "total_size_tb":  round(sum(m["size_bytes"] for m in metadata) / 1e12, 4),
        "buckets_passed": sum(1 for v in validation if v["status"] == "SUCCESS"),
        "buckets_failed": sum(1 for v in validation if v["status"] == "FAILED"),
        "overall_status": (
            "SUCCESS"
            if all(v["status"] == "SUCCESS" for v in validation)
            else "PARTIAL"
        ),
    }

    files = {
        "inventory":         os.path.join(output_dir, "inventory.json"),
        "mapping":           os.path.join(output_dir, "mapping.json"),
        "validation_report": os.path.join(output_dir, "validation_report.json"),
        "migration_summary": os.path.join(output_dir, "migration_summary.json"),
        "terraform":         tf_path,
    }

    with open(files["inventory"],         "w") as f: json.dump(metadata,   f, indent=2)
    with open(files["mapping"],           "w") as f: json.dump(mappings,   f, indent=2)
    with open(files["validation_report"], "w") as f: json.dump(validation, f, indent=2)
    with open(files["migration_summary"], "w") as f: json.dump(summary,    f, indent=2)

    print(f"\n  Summary:")
    print(f"    Buckets   : {summary['total_buckets']}")
    print(f"    Objects   : {summary['total_objects']:,}")
    print(f"    Total size: {summary['total_size_tb']} TB")
    print(f"    Passed    : {summary['buckets_passed']} / {summary['total_buckets']}")
    print(f"    Status    : {summary['overall_status']}")
    print()
    for label, path in files.items():
        print(f"    📄 {label:22s} → {path}")

    return files
