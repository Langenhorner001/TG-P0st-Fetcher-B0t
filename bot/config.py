import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_HASH", "")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is not set.")
if not OWNER_ID:
    raise ValueError("OWNER_ID environment variable is not set.")
if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
    raise ValueError("TELEGRAM_API and TELEGRAM_HASH environment variables are required.")

SESSION_FILE     = "owner_session.txt"
SUDO_USERS_FILE  = "sudo_users.txt"

# If SESSION_STRING is set as an env var, it takes priority over the session file
SESSION_STRING_ENV = os.getenv("SESSION_STRING", "").strip()

# ── Sudo Users ────────────────────────────────────────────────────────────────
# Loaded from env var at startup — comma-separated user IDs.
# e.g.  SUDO_USERS="123456789,987654321"
# Also persisted to SUDO_USERS_FILE so runtime changes survive restarts.

def _load_sudo_users() -> set[int]:
    """Load sudo users from file + env var, return as a set of ints."""
    users: set[int] = set()

    # From environment variable
    env_val = os.getenv("SUDO_USERS", "").strip()
    for part in env_val.split(","):
        part = part.strip()
        if part.isdigit():
            users.add(int(part))

    # From persisted file (runtime additions by owner)
    if os.path.exists(SUDO_USERS_FILE):
        with open(SUDO_USERS_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if line.isdigit():
                    users.add(int(line))

    return users


def _save_sudo_users(users: set[int]) -> None:
    """Persist sudo user IDs to file."""
    with open(SUDO_USERS_FILE, "w") as f:
        for uid in sorted(users):
            f.write(f"{uid}\n")


# In-memory set — mutated by /addsudo and /delsudo at runtime
SUDO_USERS: set[int] = _load_sudo_users()
