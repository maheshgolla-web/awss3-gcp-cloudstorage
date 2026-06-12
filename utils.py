"""
utils.py — Shared helper functions used across all sprints.
"""


def fmt_bytes(n: int) -> str:
    """Converts a byte count to a human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB", "PB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"
