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


def _filter_by_region(buckets: list[dict], metadata: list[dict]):
    """
    Asks the user if they want to filter the bucket list by region.
    Returns (filtered_buckets, filtered_metadata).
    If the user presses Enter, returns the original lists unchanged.
    """
    meta_map = {m["bucket_name"]: m for m in metadata}
    regions  = sorted({meta_map.get(b["bucket_name"], {}).get("region", "unknown")
                       for b in buckets})

    print("\n" + "─" * 72)
    print("  Available regions:")
    for i, r in enumerate(regions, start=1):
        count = sum(1 for b in buckets
                    if meta_map.get(b["bucket_name"], {}).get("region") == r)
        print(f"    [{i}]  {r:<20}  ({count} bucket{'s' if count != 1 else ''})")
    print("─" * 72)
    print("  Filter buckets by region? Enter a number, or press Enter to show all.")

    raw = input("  Region filter: ").strip()

    if not raw:
        return buckets, metadata

    if raw.isdigit() and 1 <= int(raw) <= len(regions):
        chosen_region = regions[int(raw) - 1]
        filtered_buckets  = [b for b in buckets
                             if meta_map.get(b["bucket_name"], {}).get("region") == chosen_region]
        filtered_metadata = [m for m in metadata if m["region"] == chosen_region]
        print(f"\n  ✅  Showing only buckets in region: {chosen_region}\n")
        return filtered_buckets, filtered_metadata

    print("  ⚠️  Invalid selection — showing all buckets.\n")
    return buckets, metadata


def select_buckets(buckets: list[dict], metadata: list[dict] = None) -> list[dict]:
    """
    Prompts the user to select which buckets to migrate.
    If metadata is provided, shows region, size, and object count per bucket,
    and offers an optional region filter first.

    Options:
      - Type 'all'         → migrate every bucket (in current filtered list)
      - Type 'none'        → skip migration entirely (returns [])
      - Type '1,3'         → migrate buckets at index 1 and 3
      - Type '2'           → migrate only bucket at index 2
    """
    if not buckets:
        return []

    # Build a lookup from bucket name → metadata row
    meta_map = {m["bucket_name"]: m for m in metadata} if metadata else {}

    # ── Optional region filter ────────────────────────────────
    if meta_map:
        buckets, metadata = _filter_by_region(buckets, metadata)
        meta_map = {m["bucket_name"]: m for m in metadata}

        if not buckets:
            print("\n  ⚠️  No buckets match that region. Nothing to migrate.\n")
            return []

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
    print("  Type 'all'  to migrate all buckets shown above.")
    print("  Type 'none' to skip migration entirely.")
    print("  Or enter numbers separated by commas  e.g.  1,3")
    print("─" * 72)

    while True:
        choice = input("  Your choice: ").strip().lower()

        if choice == "none":
            print("\n  ⏭️  No buckets selected — skipping migration.\n")
            return []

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
                      f"Please enter numbers between 1 and {len(buckets)}, "
                      f"or type 'all' / 'none'.\n")
                continue

            if not selected:
                print("  ⚠️  No buckets selected. Please try again, "
                      "or type 'none' to skip.\n")
                continue

            print(f"\n  ✅  {len(selected)} bucket(s) selected:")
            for b in selected:
                print(f"    • {b['bucket_name']}")
            print()
            return selected

        except ValueError:
            print("  ⚠️  Invalid input. Type 'all', 'none', or numbers like 1,2,3\n")
