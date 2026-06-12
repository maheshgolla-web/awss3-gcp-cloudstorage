"""
sprint0_connect.py — AWS & GCP connection using passed-in credentials.

Exports:
    connect_aws(access_key, secret_key, region)  → boto3 S3 client
    connect_gcp(project_id, key_path)            → GCS client
"""

import json
import sys


def connect_aws(access_key: str, secret_key: str, region: str = "us-east-1"):
    try:
        import boto3
    except ModuleNotFoundError:
        print("\n❌  boto3 not installed. Run: pip install boto3\n")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("  Sprint 0a — AWS Credentials & Connection")
    print("=" * 60)
    # Risk 1 fixed: never print even partial key ID — leaks key prefix
    print(f"  Region  : {region}")

    try:
        s3 = boto3.client(
            "s3",
            aws_access_key_id     = access_key,
            aws_secret_access_key = secret_key,
            region_name           = region,
        )
        s3.list_buckets()
        print("  ✅  Connected to AWS successfully.\n")
        return s3
    except Exception as e:
        err = str(e)
        # Risk 2 fixed: sanitize error messages — boto3 sometimes echoes
        # parts of the key ID back in the error string
        safe_err = err.replace(access_key, "***").replace(secret_key, "***")
        if "InvalidClientTokenId" in err or "AuthFailure" in err:
            print("\n❌  AWS credentials are invalid or expired.\n")
        elif "AccessDenied" in err:
            print("\n❌  Missing s3:ListAllMyBuckets permission.\n")
        else:
            print(f"\n❌  AWS connection failed: {safe_err}\n")
        sys.exit(1)


def connect_gcp(project_id: str, key_path: str):
    try:
        from google.cloud import storage as gcs_storage
        import google.oauth2.service_account as sa
        from google.api_core.exceptions import Forbidden
    except ModuleNotFoundError:
        print("\n❌  google-cloud-storage not installed.")
        print("    Run: pip install google-cloud-storage\n")
        sys.exit(1)

    print("=" * 60)
    print("  Sprint 0b — GCP Credentials & Connection")
    print("=" * 60)
    # Risk 1 fixed: show only filename, not full path (may contain username)
    print(f"  Key file  : .../{key_path.replace('\\\\', '/').split('/')[-1]}")
    print(f"  Project   : {project_id}")

    try:
        with open(key_path) as f:
            key_data = json.load(f)
    except FileNotFoundError:
        print(f"\n❌  Key file not found: {key_path}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌  Could not read key file: {e}\n")
        sys.exit(1)

    resolved_project = project_id or key_data.get("project_id", "")
    sa_email         = key_data.get("client_email", "unknown")

    if not resolved_project:
        print("\n❌  GCP Project ID not provided and not found in key file.\n")
        sys.exit(1)

    # Risk 3 fixed: mask service account email — reveals org structure
    sa_parts     = sa_email.split("@")
    masked_email = sa_parts[0][:4] + "****@" + sa_parts[1] if len(sa_parts) == 2 else "****"
    print(f"  SA Email  : {masked_email}")

    try:
        credentials = sa.Credentials.from_service_account_info(
            key_data,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        client   = gcs_storage.Client(project=resolved_project, credentials=credentials)
        existing = list(client.list_buckets())
        print(f"  GCS Buckets: {len(existing)} found in '{resolved_project}'")
        for b in existing:
            print(f"    • {b.name}")
        if not existing:
            print("    (no GCS buckets yet — will be created in Sprint 4)")
        print("  ✅  Connected to GCP successfully.\n")
        return client
    except Forbidden as e:
        print(f"\n❌  GCP permission denied.")
        print("    Grant Storage Admin role to your service account.\n")
        sys.exit(1)
    except Exception as e:
        # Sanitize in case error echoes key material
        safe = str(e)
        for field in ("private_key", "client_email", "client_id"):
            val = key_data.get(field, "")
            if val:
                safe = safe.replace(val, "***")
        print(f"\n❌  GCP connection failed: {safe}\n")
        sys.exit(1)
