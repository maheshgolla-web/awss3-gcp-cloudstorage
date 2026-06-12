"""
sprint1_discover.py — Discover S3 buckets and let user select which to migrate.

Exports:
    discover_buckets(s3_client) → list[dict]   (all buckets)
    select_buckets(buckets, metadata) → list[dict]   (user-selected buckets)
"""


def discover_buckets(s3_client) -> list[dict]:
    """Lists all S3 buckets in the account."""
    print("\n📦 Sprint 1 — Discovering S3 Buckets...")

    response = s3_client.list_buckets()
    buckets  = [{"bucket_name": b["Name"]} for b in response.get("Buckets", [])]

    if not buckets:
        print("  ⚠️  No buckets found in this AWS account.")
    else:
        print(f"  Found {len(buckets)} bucket(s):")
        for b in buckets:
            print(f"    • {b['bucket_name']}")

    return buckets


def select_buckets(buckets: list[dict], metadata: list[dict] = None) -> list[dict]:
    """
    Prompts the user to select which buckets to migrate.
    If metadata is provided, shows region, size, and object count per bucket.

    Options:
      - Type 'all'         → migrate every bucket
      - Type '1,3'         → migrate buckets at index 1 and 3
      - Type '2'           → migrate only bucket at index 2
    """
    if not buckets:
        return []

    # Build a lookup from bucket name → metadata row
    meta_map = {m["bucket_name"]: m for m in metadata} if metadata else {}

    print("\n" + "─" * 72)
    print("  Which buckets do you want to migrate?")
    print("─" * 72)

    if meta_map:
        # Header row
        print(f"  {'#':>3}  {'Bucket Name':<30}  {'Region':<14}  {'Size':>10}  {'Objects':>10}")
        print("  " + "─" * 68)
        for i, b in enumerate(buckets, start=1):
            name = b["bucket_name"]
            m    = meta_map.get(name, {})
            region  = m.get("region",  "unknown")
            size    = m.get("size",    "—")
            objects = m.get("objects", "—")
            obj_str = f"{objects:,}" if isinstance(objects, int) else objects
            print(f"  [{i:>2}]  {name:<30}  {region:<14}  {size:>10}  {obj_str:>10}")
    else:
        for i, b in enumerate(buckets, start=1):
            print(f"  [{i}]  {b['bucket_name']}")

    print("─" * 72)
    print("  Type 'all' to migrate all buckets.")
    print("  Or enter numbers separated by commas  e.g.  1,3")
    print("─" * 72)

    while True:
        choice = input("  Your choice: ").strip().lower()

        if choice == "all":
            selected = buckets
            print(f"\n  ✅  All {len(selected)} bucket(s) selected.\n")
            return selected

        # Parse comma-separated numbers
        try:
            indices  = [int(x.strip()) for x in choice.split(",")]
            selected = []
            invalid  = []

            for idx in indices:
                if 1 <= idx <= len(buckets):
                    bucket = buckets[idx - 1]
                    if bucket not in selected:          # avoid duplicates
                        selected.append(bucket)
                else:
                    invalid.append(idx)

            if invalid:
                print(f"  ⚠️  Invalid numbers: {invalid}. "
                      f"Please enter numbers between 1 and {len(buckets)}.\n")
                continue

            if not selected:
                print("  ⚠️  No buckets selected. Please try again.\n")
                continue

            print(f"\n  ✅  {len(selected)} bucket(s) selected:")
            for b in selected:
                print(f"    • {b['bucket_name']}")
            print()
            return selected

        except ValueError:
            print("  ⚠️  Invalid input. Type 'all' or numbers like 1,2,3\n")
