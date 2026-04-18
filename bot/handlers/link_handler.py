import asyncio
import logging
import re

from aiogram import Router, Bot
from aiogram.types import Message, MessageOriginChannel, InlineKeyboardMarkup, InlineKeyboardButton

from bot.utils.link_parser import parse_telegram_link
from bot.utils import rate_limit
from bot.utils.concurrency import fetch_semaphore
from bot.services.message_fetcher import fetch_and_deliver
from bot import user_client as uc
from bot import stats
from bot.config import OWNER_ID, SUDO_USERS

logger = logging.getLogger(__name__)
router = Router()

# Extract all Telegram post links from arbitrary text
_LINK_RE = re.compile(
    r"https?://(?:t\.me|telegram\.me)/(?:c/\d+|\w+)/\d+",
    re.IGNORECASE,
)

# Max links processed in one bulk request
BULK_LIMIT = 20


def extract_links(text: str) -> list[str]:
    """Return all Telegram post links found in text."""
    return _LINK_RE.findall(text)


def _channel_slug(link: str) -> str:
    """Extract the channel name from a t.me link, e.g. 'somechannel' or 'c/12345'."""
    m = re.search(r"t(?:elegram)?\.me/(c/\d+|\w+)/\d+", link, re.IGNORECASE)
    return m.group(1) if m else "unknown"


# ── Cover Copy (strip forward tag) ────────────────────────────────────────────

async def _cover_copy(message: Message, user_id: int | None = None) -> bool:
    """
    Re-send `message` as the bot's own message — no 'Forwarded from' header.
    Returns True on success, False on failure.
    """
    try:
        await message.copy_to(
            chat_id=message.chat.id,
            parse_mode="HTML",
        )
        stats.increment_fetched(user_id=user_id)
        return True
    except Exception as e:
        logger.warning("cover_copy failed: %s", e)
        return False


# ── Forwarded message handler ─────────────────────────────────────────────────

async def _handle_forward(message: Message, bot: Bot, user_id: int | None = None) -> bool:
    """
    Detect and process any forwarded message.
    - Channel post  → try to fetch original; fall back to cover copy.
    - Any other forward (user, hidden, group) → cover copy directly.
    Returns True if handled.
    """
    origin = message.forward_origin
    if origin is None:
        return False

    # ── Non-channel forward: user post, hidden sender, group ─────────────────
    # These don't have a re-fetchable channel message_id.
    # Just re-send as-is without the "Forwarded from" header.
    if not isinstance(origin, MessageOriginChannel):
        logger.info("Non-channel forward — cover copy (origin type: %s)", type(origin).__name__)
        success = await _cover_copy(message)
        if not success:
            await message.answer(
                "⚠️ Yeh message copy nahi ho saka.\n"
                "Shayad media type unsupported hai.",
                parse_mode="HTML",
            )
        return True

    # ── Channel post forward ──────────────────────────────────────────────────
    chat = origin.chat
    source_message_id = origin.message_id

    if chat.username:
        source_chat_id = f"@{chat.username}"
    else:
        source_chat_id = str(chat.id)

    channel_name = chat.title or chat.username or str(chat.id)
    logger.info(
        "Channel forward from '%s' (id=%s), message_id=%s",
        channel_name, chat.id, source_message_id,
    )

    # If user client is not active, fall back to cover copy
    if not uc.is_logged_in():
        logger.info("User client offline — using cover copy for channel forward")
        success = await _cover_copy(message)
        if not success:
            await message.answer(
                "⚠️ <b>User client active nahi hai</b> aur cover copy bhi fail ho gayi.\n"
                "SESSION_STRING set karo ya /login karo.",
                parse_mode="HTML",
            )
        return True

    status_msg = await message.answer("⏳ Fetching original post...")
    result = await fetch_and_deliver(
        bot=bot,
        source_chat_id=source_chat_id,
        message_id=source_message_id,
        destination_chat_id=message.chat.id,
    )
    try:
        await status_msg.delete()
    except Exception:
        pass

    if result["success"]:
        stats.increment_fetched(user_id=user_id)
        return True

    # Fetch failed — use cover copy as fallback
    error = result.get("error", "")
    logger.info("Fetch failed (%s) — using cover copy fallback for id=%s", error, source_message_id)
    success = await _cover_copy(message, user_id=user_id)
    if not success:
        stats.increment_failed(user_id=user_id)
        await _send_error(message, error)

    return True


# ── Main catch-all handler ────────────────────────────────────────────────────

@router.message()
async def handle_message(message: Message, bot: Bot):
    # Only owner + sudo users may use the bot
    user_id = message.from_user.id if message.from_user else None
    if user_id is None or (user_id != OWNER_ID and user_id not in SUDO_USERS):
        if user_id:
            stats.track_user(user_id)
        contact_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text="👤 Owner se Contact Karo",
                url=f"tg://user?id={OWNER_ID}",
            )
        ]])
        await message.answer(
            "⛔ <b>Access Denied!</b>\n\n"
            "Tumhein is bot ka access nahi hai.\n"
            "Permission ke liye owner se rabta karo 👇",
            parse_mode="HTML",
            reply_markup=contact_kb,
        )
        return

    # Track user + apply per-user rate limit
    stats.track_user(user_id)
    allowed, retry = rate_limit.check(user_id, owner_id=OWNER_ID)
    if not allowed:
        await message.answer(
            f"🚦 <b>Rate limit hit.</b>\n"
            f"Bohat tezi se requests aa rahi hain.\n"
            f"⏳ <b>{retry}s</b> baad try karo.",
            parse_mode="HTML",
        )
        return

    # ── Forwarded post ────────────────────────────────────────────────────────
    if await _handle_forward(message, bot, user_id=user_id):
        return

    # ── Get message text ──────────────────────────────────────────────────────
    text = (message.text or message.caption or "").strip()

    # ── Media with no text (photo, video, doc, etc.) ─────────────────────────
    # Re-send it as the bot's own message (cover copy style)
    if not text:
        if (message.photo or message.video or message.document or
                message.audio or message.voice or message.video_note or
                message.sticker or message.animation):
            logger.info("Media message with no text — cover copy")
            success = await _cover_copy(message, user_id=user_id)
            if not success:
                await message.answer(
                    "⚠️ Media copy nahi ho saka — shayad unsupported type hai."
                )
            return

        # Truly empty message
        await message.answer(
            "📎 Koi link, media, ya text nahi mila.\n\n"
            "• Telegram post link paste karo\n"
            "• Ya koi bhi post forward karo\n\n"
            "Help ke liye /help likho.",
        )
        return

    # ── Check for Telegram post links ─────────────────────────────────────────
    raw_links = extract_links(text)

    # ── No links found → cover copy / echo text ───────────────────────────────
    if not raw_links:
        # If message has media + caption → cover copy (strip forward tag)
        if message.photo or message.video or message.document or message.audio:
            logger.info("Media+caption, no links — cover copy")
            success = await _cover_copy(message, user_id=user_id)
            if not success:
                await message.answer("⚠️ Copy nahi ho saka.")
            return

        # Plain text → echo back as bot's own message
        logger.info("Plain text, no links — echoing back")
        try:
            await message.copy_to(
                chat_id=message.chat.id,
                parse_mode="HTML",
            )
            stats.increment_fetched(user_id=user_id)
        except Exception:
            # Fallback: send text directly
            await message.answer(text, parse_mode="HTML")
            stats.increment_fetched(user_id=user_id)
        return

    # ── Has links → fetch them ────────────────────────────────────────────────
    if not uc.is_logged_in():
        await message.answer(
            "⚠️ <b>User client active nahi hai.</b>\n\n"
            "SESSION_STRING secret add karo ya /login karo.",
            parse_mode="HTML",
        )
        return

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_links: list[str] = []
    for lnk in raw_links:
        if lnk not in seen:
            seen.add(lnk)
            unique_links.append(lnk)

    if len(unique_links) > BULK_LIMIT:
        await message.answer(
            f"⚠️ Bahut zyada links — sirf pehle {BULK_LIMIT} process honge."
        )
        unique_links = unique_links[:BULK_LIMIT]

    is_bulk = len(unique_links) > 1

    # ── Single link ───────────────────────────────────────────────────────────
    if not is_bulk:
        link = unique_links[0]
        parsed = parse_telegram_link(link)
        if parsed is None:
            await message.answer(
                "❌ <b>Invalid link format.</b>\n\n"
                "Sahi format:\n"
                "• <code>https://t.me/channelname/123</code>",
                parse_mode="HTML",
            )
            return

        status_msg = await message.answer("⏳ Fetching post...")
        chat_id, msg_id = parsed
        async with fetch_semaphore:
            result = await fetch_and_deliver(
                bot=bot,
                source_chat_id=chat_id,
                message_id=msg_id,
                destination_chat_id=message.chat.id,
            )
        try:
            await status_msg.delete()
        except Exception:
            pass

        if result["success"]:
            stats.increment_fetched(user_id=user_id, channel=_channel_slug(link))
        else:
            stats.increment_failed(user_id=user_id)
            await _send_error(message, result["error"])
        return

    # ── Bulk links ────────────────────────────────────────────────────────────
    status_msg = await message.answer(
        f"⏳ Fetching <b>{len(unique_links)}</b> posts...",
        parse_mode="HTML",
    )

    ok = 0
    failed = 0

    for i, link in enumerate(unique_links, start=1):
        parsed = parse_telegram_link(link)
        if parsed is None:
            failed += 1
            await message.answer(
                f"❌ <b>Link {i}:</b> Invalid format — skip.\n"
                f"<code>{link}</code>",
                parse_mode="HTML",
            )
            continue

        chat_id, msg_id = parsed
        async with fetch_semaphore:
            result = await fetch_and_deliver(
                bot=bot,
                source_chat_id=chat_id,
                message_id=msg_id,
                destination_chat_id=message.chat.id,
            )

        if result["success"]:
            ok += 1
            stats.increment_fetched(user_id=user_id, channel=_channel_slug(link))
        else:
            failed += 1
            stats.increment_failed(user_id=user_id)
            await message.answer(
                f"❌ <b>Link {i} failed:</b> {_error_text(result['error'])}\n"
                f"<code>{link}</code>",
                parse_mode="HTML",
            )

        if i < len(unique_links):
            await asyncio.sleep(0.5)

    try:
        await status_msg.delete()
    except Exception:
        pass

    summary = f"✅ Done — {ok} delivered"
    if failed:
        summary += f", {failed} failed"
    await message.answer(summary)


# ── Error helpers ─────────────────────────────────────────────────────────────

def _error_text(error: str) -> str:
    mapping = {
        "not_logged_in":     "User client active nahi — SESSION_STRING check karo.",
        "session_expired":   "Session expire — SESSION_STRING dobara set karo.",
        "not_found":         "Message nahi mila — delete ho gaya ya ID galat hai.",
        "forbidden":         "Channel access nahi — account member hona chahiye.",
        "chat_not_found":    "Channel nahi mila — link check karo.",
        "protected_content": (
            "🔒 Yeh post un-fetchable hai.\n"
            "Possible: Story / Game / unsupported type, ya account is channel\n"
            "ka member nahi hai. Channel join karke try karo."
        ),
        "empty_message": (
            "⚠️ Message empty mila — shayad delete ho gaya."
        ),
    }
    for key, msg_text in mapping.items():
        if error == key or error.startswith(key):
            return msg_text
    return error


async def _send_error(message: Message, error: str):
    text = _error_text(error)
    await message.answer(
        f"⚠️ {text}",
        parse_mode="HTML",
    )
