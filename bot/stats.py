"""
Persistent stats for the bot.

Tracks lifetime + session counters and saves to JSON so restarts
don't wipe history. Also tracks per-user and per-channel usage so
we can surface "top users" and "top channels" in /stats.
"""

import json
import threading
import time
from collections import Counter
from pathlib import Path

STATS_FILE = Path(__file__).resolve().parent.parent / "fetcher_stats.json"

_start_time: float = time.time()
_lock = threading.Lock()

# Session (resets on restart)
messages_fetched: int = 0
messages_failed: int = 0

# Lifetime (persisted)
lifetime_fetched: int = 0
lifetime_failed: int = 0
lifetime_started_at: float = time.time()

# Per-user / per-channel counters (persisted)
user_counts: Counter = Counter()      # user_id -> fetch count
channel_counts: Counter = Counter()   # channel slug -> fetch count
known_users: set = set()              # all user_ids who interacted (for /broadcast)


# ─── Persistence ──────────────────────────────────────────────────────────────

def load():
    """Load persisted stats from disk. Safe to call multiple times."""
    global lifetime_fetched, lifetime_failed, lifetime_started_at
    global user_counts, channel_counts, known_users
    if not STATS_FILE.exists():
        return
    try:
        data = json.loads(STATS_FILE.read_text())
        lifetime_fetched   = int(data.get("lifetime_fetched", 0))
        lifetime_failed    = int(data.get("lifetime_failed", 0))
        lifetime_started_at = float(data.get("lifetime_started_at", time.time()))
        user_counts        = Counter({int(k): v for k, v in data.get("user_counts", {}).items()})
        channel_counts     = Counter(data.get("channel_counts", {}))
        known_users        = set(int(u) for u in data.get("known_users", []))
    except Exception:
        pass


def save():
    """Persist stats to disk. Best-effort, never raises."""
    try:
        STATS_FILE.write_text(json.dumps({
            "lifetime_fetched":   lifetime_fetched,
            "lifetime_failed":    lifetime_failed,
            "lifetime_started_at": lifetime_started_at,
            "user_counts":        dict(user_counts),
            "channel_counts":     dict(channel_counts),
            "known_users":        sorted(known_users),
        }, indent=2))
    except Exception:
        pass


# ─── Counters ─────────────────────────────────────────────────────────────────

def increment_fetched(user_id: int | None = None, channel: str | None = None):
    global messages_fetched, lifetime_fetched
    with _lock:
        messages_fetched += 1
        lifetime_fetched += 1
        if user_id:
            user_counts[user_id] += 1
            known_users.add(user_id)
        if channel:
            channel_counts[channel] += 1
        save()


def increment_failed(user_id: int | None = None):
    global messages_failed, lifetime_failed
    with _lock:
        messages_failed += 1
        lifetime_failed += 1
        if user_id:
            known_users.add(user_id)
        save()


def track_user(user_id: int):
    """Mark a user as having interacted with the bot (for /broadcast)."""
    if not user_id:
        return
    with _lock:
        if user_id not in known_users:
            known_users.add(user_id)
            save()


# ─── Helpers ──────────────────────────────────────────────────────────────────

def get_uptime() -> str:
    return _human_duration(int(time.time() - _start_time))


def get_lifetime() -> str:
    return _human_duration(int(time.time() - lifetime_started_at))


def _human_duration(seconds: int) -> str:
    days, rem  = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    parts = []
    if days:  parts.append(f"{days}d")
    if hours: parts.append(f"{hours}h")
    if mins:  parts.append(f"{mins}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def top_users(n: int = 5) -> list[tuple[int, int]]:
    return user_counts.most_common(n)


def top_channels(n: int = 5) -> list[tuple[str, int]]:
    return channel_counts.most_common(n)


# Auto-load on import
load()
