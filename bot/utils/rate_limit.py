"""
Per-user sliding-window rate limiter.

Default: max 30 fetch requests per 60 seconds per user.
Owner is exempt.
"""

import time
from collections import defaultdict, deque

WINDOW_SECONDS = 60
MAX_PER_WINDOW = 30

_buckets: dict[int, deque[float]] = defaultdict(deque)


def check(user_id: int, owner_id: int = 0) -> tuple[bool, int]:
    """
    Returns (allowed, retry_after_seconds).
    If allowed, retry_after_seconds is 0.
    """
    if user_id == owner_id:
        return True, 0

    now = time.monotonic()
    bucket = _buckets[user_id]

    # Drop entries older than the window
    while bucket and (now - bucket[0]) > WINDOW_SECONDS:
        bucket.popleft()

    if len(bucket) >= MAX_PER_WINDOW:
        retry = int(WINDOW_SECONDS - (now - bucket[0])) + 1
        return False, max(retry, 1)

    bucket.append(now)
    return True, 0
