"""Small, dependency-free helpers for exact per-link traffic quota accounting."""


def quota_allowance(link: dict | None, requested_bytes: int) -> int:
    """Return how many bytes from this chunk may be relayed without exceeding quota.

    A zero/non-positive limit means unlimited. Invalid counters or non-positive
    chunks fail closed. The caller remains responsible for active/expiry checks.
    """
    if not link or not isinstance(requested_bytes, int) or requested_bytes <= 0:
        return 0
    try:
        limit = int(link.get("limit_bytes", 0) or 0)
        used = int(link.get("used_bytes", 0) or 0)
    except (TypeError, ValueError):
        return 0

    if limit <= 0:
        return requested_bytes
    return min(requested_bytes, max(0, limit - used))
