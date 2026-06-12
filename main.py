"""
main.py — Entry point. Asks credentials one by one interactively.

Usage:
    python main.py                        # fully interactive
    python main.py --key /path/to/key.json
    GCP_KEY_PATH=/path/to/key.json python main.py

Install dependencies:
    pip install boto3 google-cloud-storage
"""

import argparse
import getpass
import glob
import os
import sys

from sprint0_connect        import connect_aws, connect_gcp
from sprint1_discover       import discover_buckets, select_buckets
from sprint2_metadata       import get_bucket_metadata
from sprint3_mapping        import generate_mapping
from sprint4_create_buckets import create_gcs_buckets
from sprint5_migrate        import start_migration
from sprint6_progress       import get_migration_status
from sprint7_validate       import validate_migration
from sprint8_report         import generate_report
from config                 import DOWNLOADS_PATH, OUTPUT_DIR


# ─────────────────────────────────────────────────────────────
# GCP Key Resolution
# ─────────────────────────────────────────────────────────────
def _auto_find_gcp_key() -> str | None:
    """
    Searches well-known locations for a GCP service-account JSON file.
    Returns the first match, or None if nothing is found.

    Priority:
      1. Current working directory  (where the developer runs the script)
      2. Same directory as main.py  (useful when script is installed)
      3. Home directory
      4. ~/Downloads                (common manual-download spot)
    """
    search_dirs = [
        os.getcwd(),
        os.path.dirname(os.path.abspath(__file__)),
        os.path.expanduser("~"),
        os.path.expanduser("~/Downloads"),
    ]
    # Accepts any *.json that looks like a service-account key
    patterns = ["gcp-key.json", "gcp_key.json", "service-account*.json",
                "service_account*.json", "*-key.json", "*serviceaccount*.json"]

    seen = set()
    for d in search_dirs:
        for pat in patterns:
            for match in glob.glob(os.path.join(d, pat)):
                if match not in seen and os.path.isfile(match):
                    seen.add(match)
                    return match          # return first hit
    return None


def _open_file_picker() -> str | None:
    """
    Opens a native OS file picker dialog so the user can browse
    and select the GCP JSON key file visually.

    Works on Windows, macOS, and Linux (requires tkinter — ships
    with Python on Windows/macOS; on Linux: sudo apt install python3-tk).

    Returns the selected path, or None if cancelled / tkinter unavailable.
    """
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()          # hide the empty root window
        root.attributes("-topmost", True)   # bring dialog to front

        path = filedialog.askopenfilename(
            title       = "Select your GCP service-account JSON key file",
            filetypes   = [("JSON key files", "*.json"), ("All files", "*.*")],
            initialdir  = os.path.expanduser("~/Downloads"),
        )
        root.destroy()
        return path if path else None

    except Exception:
        return None   # tkinter not available — fall through to manual prompt


def resolve_gcp_key(cli_key: str | None) -> str:
    """
    Returns a valid GCP key file path using this priority:
      1. --key CLI argument
      2. GCP_KEY_PATH environment variable
      3. Auto-scan common locations
      4. File picker dialog (GUI browse)
      5. Manual path prompt (last resort)
    """
    # ── 1. CLI argument ───────────────────────────────────────
    if cli_key:
        if os.path.isfile(cli_key):
            print(f"  ✅  Using key from --key flag : .../{os.path.basename(cli_key)}")
            return cli_key
        print(f"  ⚠️  --key path not found: {cli_key}")

    # ── 2. Environment variable ───────────────────────────────
    env_key = os.environ.get("GCP_KEY_PATH", "").strip()
    if env_key:
        if os.path.isfile(env_key):
            print(f"  ✅  Using key from GCP_KEY_PATH : .../{os.path.basename(env_key)}")
            return env_key
        print(f"  ⚠️  GCP_KEY_PATH set but file not found: {env_key}")

    # ── 3. Auto-scan ──────────────────────────────────────────
    found = _auto_find_gcp_key()
    if found:
        print(f"  ✅  Auto-detected key file : .../{os.path.basename(found)}")
        use = input("     Use this file? (yes/no, default: yes) : ").strip().lower()
        if use in ("", "yes", "y"):
            return found
        print("  Skipping auto-detected file.")

    # ── 4. File picker dialog ─────────────────────────────────
    print()
    print("  ℹ️   No GCP key file found automatically.")
    print("  Opening file picker — select your GCP JSON key file...")
    picked = _open_file_picker()

    if picked and os.path.isfile(picked):
        print(f"  ✅  Selected via file picker : .../{os.path.basename(picked)}")
        return picked

    if picked is None:
        print("  ⚠️  File picker unavailable or cancelled.")

    # ── 5. Manual prompt (last resort) ───────────────────────
    print()
    print("  Enter the full path to your GCP JSON key file manually.")
    print("  Tip: drag-and-drop the file into this terminal window.")
    print()

    while True:
        path = input("  GCP Key File Path : ").strip().strip('"').strip("'")
        if os.path.isfile(path):
            return path
        print(f"  ⚠️  File not found: {path}  — please try again.\n")


# ─────────────────────────────────────────────────────────────
# Interactive Credential Collection
# ─────────────────────────────────────────────────────────────
def ask_credentials(cli_key: str | None) -> tuple:
    print("=" * 60)
    print("  AWS → GCP Migration Tool")
    print("=" * 60)
    print("\n  Enter your credentials below.")
    print("  (Secret Key is hidden while typing)\n")

    # ── AWS ──────────────────────────────────────────────────
    print("── AWS Credentials ──────────────────────────────────────")

    while True:
        access_key = input("  AWS Access Key ID     : ").strip()
        if access_key:
            break
        print("  ⚠️  Access Key cannot be empty.\n")

    while True:
        secret_key = getpass.getpass("  AWS Secret Access Key : ").strip()
        if secret_key:
            break
        print("  ⚠️  Secret Key cannot be empty.\n")

    AWS_REGIONS = [
        "us-east-1",      "us-east-2",      "us-west-1",      "us-west-2",
        "af-south-1",
        "ap-east-1",      "ap-south-1",     "ap-south-2",
        "ap-southeast-1", "ap-southeast-2", "ap-southeast-3", "ap-southeast-4",
        "ap-northeast-1", "ap-northeast-2", "ap-northeast-3",
        "ca-central-1",   "ca-west-1",
        "eu-central-1",   "eu-central-2",
        "eu-west-1",      "eu-west-2",      "eu-west-3",
        "eu-north-1",     "eu-south-1",     "eu-south-2",
        "il-central-1",
        "me-central-1",   "me-south-1",
        "sa-east-1",
    ]

    print("\n  AWS Regions:")
    print("  " + "─" * 50)
    col = 0
    for i, r in enumerate(AWS_REGIONS, start=1):
        print(f"  [{i:>2}]  {r:<22}", end="")
        col += 1
        if col == 2:
            print()
            col = 0
    if col:
        print()
    print("  " + "─" * 50)

    default_idx = AWS_REGIONS.index("us-east-1") + 1
    while True:
        raw = input(f"  Select region number (default: {default_idx} = us-east-1) : ").strip()
        if not raw:
            region = "us-east-1"
            print(f"  Using default region: {region}")
            break
        if raw.isdigit() and 1 <= int(raw) <= len(AWS_REGIONS):
            region = AWS_REGIONS[int(raw) - 1]
            print(f"  Selected region: {region}")
            break
        print(f"  ⚠️  Enter a number between 1 and {len(AWS_REGIONS)}.\n")

    # ── GCP ──────────────────────────────────────────────────
    print("\n── GCP Credentials ──────────────────────────────────────")

    while True:
        gcp_project = input("  GCP Project ID : ").strip()
        if gcp_project:
            break
        print("  ⚠️  Project ID cannot be empty.\n")

    gcp_key = resolve_gcp_key(cli_key)

    print("\n" + "─" * 60)
    print("  Summary of inputs:")
    print(f"    AWS Key ID   : {'*' * 20}")
    print(f"    AWS Region   : {region}")
    print(f"    GCP Project  : {gcp_project}")
    print(f"    GCP Key File : {gcp_key}")
    print("─" * 60)

    confirm = input("\n  Proceed with migration? (yes/no): ").strip().lower()
    if confirm not in ("yes", "y"):
        print("\n  Cancelled. Re-run main.py to start again.\n")
        sys.exit(0)

    return access_key, secret_key, region, gcp_project, gcp_key


# ─────────────────────────────────────────────────────────────
# Main Flow
# ─────────────────────────────────────────────────────────────
def run_full_migration(cli_key: str | None = None):
    access_key, secret_key, region, gcp_project, gcp_key = ask_credentials(cli_key)

    # Sprint 0 — Connect
    s3  = connect_aws(access_key, secret_key, region)
    gcs = connect_gcp(gcp_project, gcp_key)

    # Sprint 1 — Discover all buckets
    all_buckets = discover_buckets(s3)
    if not all_buckets:
        print("\n⚠️  No S3 buckets found. Exiting.")
        return

    # Sprint 2 — Fetch metadata for ALL buckets (needed for the selection table)
    all_metadata = get_bucket_metadata(s3, all_buckets)

    # Sprint 1 (selection) — Show rich table and let user pick
    buckets = select_buckets(all_buckets, metadata=all_metadata)
    if not buckets:
        print("\n⚠️  No buckets selected. Exiting.")
        return

    # Filter metadata down to only the selected buckets
    selected_names = {b["bucket_name"] for b in buckets}
    metadata = [m for m in all_metadata if m["bucket_name"] in selected_names]

    # Sprint 3 — Mapping
    mappings = generate_mapping(metadata)

    # Sprint 4 — Create GCS Buckets
    tf_path = create_gcs_buckets(gcs, mappings)

    # Sprint 5 — Migrate
    jobs = start_migration(s3, gcs, mappings)

    # Sprint 6 — Progress
    statuses = get_migration_status(s3, gcs, jobs, metadata)

    # Sprint 7 — Validate
    validation = validate_migration(gcs, metadata)

    # Sprint 8 — Report
    generate_report(buckets, metadata, mappings, validation, tf_path)

    print("\n" + "=" * 60)
    print("  Migration pipeline complete.")
    print(f"  All files saved to: {OUTPUT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AWS S3 → GCP Migration Tool")
    parser.add_argument(
        "--key", metavar="PATH",
        help="Path to GCP service-account JSON key file"
    )
    args = parser.parse_args()
    run_full_migration(cli_key=args.key)
