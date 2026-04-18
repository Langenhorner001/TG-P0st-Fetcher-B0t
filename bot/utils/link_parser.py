import re
from typing import Optional, Tuple

# Compiled once at module load — not on every function call
_PRIVATE_PATTERN = re.compile(
    r"https?://(?:t\.me|telegram\.me)/c/(\d+)/(\d+)"
)
_PUBLIC_PATTERN = re.compile(
    r"https?://(?:t\.me|telegram\.me)/([a-zA-Z][a-zA-Z0-9_]{2,})/(\d+)"
)


def parse_telegram_link(link: str) -> Optional[Tuple[str, int]]:
    """
    Parse a Telegram post link and return (chat_identifier, message_id).

    Supported formats:
      - https://t.me/channelname/123
      - https://t.me/c/channelid/123
      - https://telegram.me/channelname/123

    Returns:
      (chat_identifier, message_id) where chat_identifier is either
      '@username' or a numeric channel ID (negative int), or None if invalid.
    """
    link = link.strip()

    # Private channel: https://t.me/c/1234567890/123
    match = _PRIVATE_PATTERN.match(link)
    if match:
        channel_id = int("-100" + match.group(1))
        message_id = int(match.group(2))
        return str(channel_id), message_id

    # Public channel: https://t.me/channelname/123  (username min 3 chars)
    match = _PUBLIC_PATTERN.match(link)
    if match:
        username = "@" + match.group(1)
        message_id = int(match.group(2))
        return username, message_id

    return None
