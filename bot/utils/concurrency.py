"""
Global asyncio semaphore for pyrogram (user-client) calls.

Limits how many fetches run in parallel — protects us from Telegram
FloodWait by serialising bursts.

Semaphore is created lazily on first use so it always binds to the
running event loop (avoids "attached to different loop" errors).
"""

import asyncio
from contextlib import asynccontextmanager

# Tune: 4 simultaneous fetches is comfortable for most accounts
MAX_CONCURRENT_FETCHES = 4

_semaphore: asyncio.Semaphore | None = None


def _get() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)
    return _semaphore


class _FetchSemaphore:
    """Proxy so callers can write `async with fetch_semaphore:` without
    worrying about event-loop init order."""
    async def __aenter__(self):
        await _get().acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        _get().release()


fetch_semaphore = _FetchSemaphore()
