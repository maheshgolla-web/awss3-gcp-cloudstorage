"""
config.py — Static settings only (no credentials, no hardcoded user paths).
"""

import os

# Output directory: respects OUTPUT_DIR env var, otherwise ~/aws_gcp_migration/artifacts
OUTPUT_DIR = os.environ.get(
    "OUTPUT_DIR",
    os.path.join(os.path.expanduser("~"), "aws_gcp_migration", "artifacts"),
)

# Legacy alias kept so sprint4 / sprint8 still import without changes
DOWNLOADS_PATH = os.path.dirname(OUTPUT_DIR)

STORAGE_CLASS_MAP = {
    "STANDARD":            "STANDARD",
    "STANDARD_IA":         "NEARLINE",
    "ONEZONE_IA":          "NEARLINE",
    "GLACIER":             "ARCHIVE",
    "GLACIER_IR":          "ARCHIVE",
    "DEEP_ARCHIVE":        "ARCHIVE",
    "INTELLIGENT_TIERING": "STANDARD",
    "REDUCED_REDUNDANCY":  "STANDARD",
}
