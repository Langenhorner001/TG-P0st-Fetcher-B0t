import logging
import os
from io import BytesIO

from pyrogram import Client, raw as pyro_raw
from pyrogram.errors import (
    SessionPasswordNeeded,
    PhoneCodeInvalid,
    PhoneCodeExpired,
    FloodWait,
    UsernameNotOccupied,
    ChannelInvalid,
    ChannelPrivate,
    MsgIdInvalid,
    AuthKeyUnregistered,
    AuthKeyInvalid,
    UserDeactivated,
    UserDeactivatedBan,
)
from pyrogram.types import Message as PyroMessage

from bot.config import TELEGRAM_API_ID, TELEGRAM_API_HASH, SESSION_FILE, SESSION_STRING_ENV

logger = logging.getLogger(__name__)

# Singleton active user client (used for fetching messages)
_user_client: Client | None = None

# Temporary login client (used only during the /login flow)
_login_client: Client | None = None

LOGIN_SESSION_NAME = "owner_login_tmp"

_AUTH_ERRORS = (
    AuthKeyUnregistered,
    AuthKeyInvalid,
    UserDeactivated,
    UserDeactivatedBan,
)


# ── helpers ──────────────────────────────────────────────────────────────────

def _load_session_string() -> str:
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r") as f:
            return f.read().strip()
    return ""


def _save_session_string(session_string: str):
    with open(SESSION_FILE, "w") as f:
        f.write(session_string)
    logger.info("Session string saved to %s", SESSION_FILE)


def _clear_session():
    global _user_client
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)
        logger.warning("Stale session file deleted.")
    _user_client = None


def _clean_login_tmp():
    """Remove leftover temporary login session files."""
    for suffix in ["", ".session", ".session-journal"]:
        path = LOGIN_SESSION_NAME + suffix
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass


# ── public state ─────────────────────────────────────────────────────────────

def get_user_client() -> Client | None:
    return _user_client


def is_logged_in() -> bool:
    return _user_client is not None and _user_client.is_connected


# ── lifecycle ─────────────────────────────────────────────────────────────────

async def start_user_client() -> bool:
    """
    Start user client from the best available session source:
      1. SESSION_STRING env var (set in Replit Secrets) — highest priority
      2. Saved session file (from a previous /login)
    Returns True if successfully started.
    """
    global _user_client

    # Priority 1: SESSION_STRING from environment
    session_string = SESSION_STRING_ENV
    source = "SESSION_STRING env var"

    # Priority 2: session file saved by /login flow
    if not session_string:
        session_string = _load_session_string()
        source = "saved session file"

    if not session_string:
        logger.info("No session found. Owner must set SESSION_STRING secret or use /login.")
        return False

    try:
        _user_client = Client(
            name="owner",
            api_id=TELEGRAM_API_ID,
            api_hash=TELEGRAM_API_HASH,
            session_string=session_string,
            in_memory=True,
        )
        await _user_client.start()
        me = await _user_client.get_me()
        logger.info("User client started from %s as: %s (id=%s)", source, me.first_name, me.id)
        return True
    except _AUTH_ERRORS as e:
        logger.error("Session invalid/revoked (%s) from %s. Clearing.", e, source)
        _clear_session()
        return False
    except Exception as e:
        logger.error("Failed to start user client from %s: %s", source, e)
        _user_client = None
        return False


async def stop_user_client():
    global _user_client
    if _user_client:
        try:
            if _user_client.is_connected:
                await _user_client.stop()
        except Exception:
            pass
        logger.info("User client stopped.")
    _user_client = None


# ── login flow ────────────────────────────────────────────────────────────────

async def login_send_code(phone: str) -> dict:
    """
    Request OTP for the given phone number.
    Uses a file-based session so reconnects don't lose auth state.
    """
    global _login_client

    # Stop any previous login attempt cleanly
    if _login_client:
        try:
            await _login_client.disconnect()
        except Exception:
            pass
        _login_client = None
    _clean_login_tmp()

    try:
        # File-based session is more resilient to disconnects than in_memory
        client = Client(
            name=LOGIN_SESSION_NAME,
            api_id=TELEGRAM_API_ID,
            api_hash=TELEGRAM_API_HASH,
            workdir=".",
        )
        await client.connect()
        sent = await client.send_code(phone)
        _login_client = client
        logger.info("OTP sent to %s (hash prefix: %s...)", phone, sent.phone_code_hash[:6])
        return {"success": True, "phone_code_hash": sent.phone_code_hash}
    except FloodWait as e:
        _clean_login_tmp()
        return {"success": False, "error": f"flood_wait:{e.value}"}
    except Exception as e:
        _clean_login_tmp()
        return {"success": False, "error": str(e)}


async def login_sign_in(phone: str, code: str, phone_code_hash: str) -> dict:
    """Complete sign-in with OTP code."""
    global _login_client
    if _login_client is None:
        return {"success": False, "error": "session_lost"}
    try:
        # Ensure connected before signing in
        if not _login_client.is_connected:
            await _login_client.connect()

        await _login_client.sign_in(
            phone_number=phone,
            phone_code_hash=phone_code_hash,
            phone_code=code,
        )
        session_string = await _login_client.export_session_string()
        _save_session_string(session_string)
        return {"success": True, "needs_2fa": False}
    except SessionPasswordNeeded:
        return {"success": False, "needs_2fa": True}
    except PhoneCodeInvalid:
        return {"success": False, "error": "invalid_code"}
    except PhoneCodeExpired:
        return {"success": False, "error": "expired_code"}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        # Always clean up login client and tmp files after sign_in attempt
        try:
            await _login_client.disconnect()
        except Exception:
            pass
        _login_client = None
        _clean_login_tmp()


async def login_check_password(password: str) -> dict:
    """Submit 2FA password."""
    global _login_client
    if _login_client is None:
        return {"success": False, "error": "session_lost"}
    try:
        if not _login_client.is_connected:
            await _login_client.connect()
        await _login_client.check_password(password)
        session_string = await _login_client.export_session_string()
        _save_session_string(session_string)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        try:
            await _login_client.disconnect()
        except Exception:
            pass
        _login_client = None
        _clean_login_tmp()


# ── message fetching ──────────────────────────────────────────────────────────

def _msg_has_content(msg: PyroMessage) -> bool:
    """Return True if Pyrogram successfully parsed any content from this message."""
    return bool(
        msg.text or msg.caption or msg.media
        or msg.photo or msg.video or msg.document
        or msg.audio or msg.voice or msg.video_note
        or msg.sticker or msg.animation or msg.contact
        or msg.location or msg.venue or msg.poll
        or msg.service
        or getattr(msg, "web_page", None)
        or getattr(msg, "dice", None)
        or getattr(msg, "game", None)
        or getattr(msg, "has_protected_content", False)
    )


async def fetch_message_via_user(chat_id: str, message_id: int) -> dict:
    if _user_client is None or not _user_client.is_connected:
        return {"success": False, "pyro_message": None, "error": "not_logged_in"}

    try:
        msg: PyroMessage = await _user_client.get_messages(
            chat_id=chat_id,
            message_ids=message_id,
        )
        if msg is None or msg.empty:
            return {"success": False, "pyro_message": None, "error": "not_found"}

        is_protected = getattr(msg, "has_protected_content", False) or \
                       getattr(getattr(msg, "chat", None), "has_protected_content", False)

        # Has parseable content → return it immediately
        if _msg_has_content(msg):
            return {"success": True, "pyro_message": msg, "error": None}

        # ── No parsed content → run fallbacks. ────────────────────────────────
        # IMPORTANT: user-account `download_media` works even on protected
        # channels, so as long as we can recover ANY message object with
        # media metadata, we can deliver it via the bot.
        logger.info(
            "Message id=%s has no parsed content (protected=%s) — trying fallbacks.",
            message_id, is_protected,
        )

        # Fallback 1: get_chat_history (different API path)
        history_msg = await _history_fetch_fallback(chat_id, message_id)
        if history_msg is not None and _msg_has_content(history_msg):
            logger.info("History fallback succeeded for id=%s", message_id)
            return {"success": True, "pyro_message": history_msg, "error": None}

        # Fallback 2: raw Telegram API (works on protected channels).
        # IMPORTANT: keep the raw_msg even if `_msg_has_content` is False,
        # so the delivery layer can attempt downloads on the raw media object
        # AND the diagnostic dump shows what raw API actually returned.
        raw_msg = await _raw_fetch_fallback(chat_id, message_id)
        if raw_msg is not None and _msg_has_content(raw_msg):
            logger.info("Raw API fallback succeeded for id=%s", message_id)
            return {"success": True, "pyro_message": raw_msg, "error": None}

        # Fallback 3: forward to Saved Messages — only useful when channel
        # is NOT protected (forwarding fails on protected channels).
        if not is_protected:
            fwd_msg = await _forward_fetch_fallback(chat_id, message_id)
            if fwd_msg is not None and _msg_has_content(fwd_msg):
                logger.info("Forward fallback succeeded for id=%s", message_id)
                return {"success": True, "pyro_message": fwd_msg, "error": None}
        else:
            logger.info("Skipping forward fallback (channel is protected).")

        # Last resort: prefer raw_msg (carries _raw_msg debug info + may allow
        # raw download). Fall back to original msg if raw fetch failed entirely.
        last_msg = raw_msg if raw_msg is not None else (msg if msg and not msg.empty else None)
        if last_msg is not None:
            # Propagate _raw_msg from raw_msg → original msg so describe_message
            # has visibility either way.
            if raw_msg is not None and msg is not None:
                try:
                    msg._raw_msg = getattr(raw_msg, "_raw_msg", None)
                except Exception:
                    pass
            logger.info(
                "All fallbacks empty — returning %s for raw download attempt (id=%s)",
                "raw_msg" if last_msg is raw_msg else "original_msg", message_id,
            )
            return {"success": True, "pyro_message": last_msg, "error": None}

        logger.warning("All fallbacks failed for id=%s (protected=%s)", message_id, is_protected)
        return {
            "success": False,
            "pyro_message": None,
            "error": "protected_content" if is_protected else "not_found",
        }

    except _AUTH_ERRORS as e:
        logger.error("Session expired during fetch: %s — clearing session.", e)
        _clear_session()
        return {"success": False, "pyro_message": None, "error": "session_expired"}
    except (ChannelInvalid, ChannelPrivate):
        return {"success": False, "pyro_message": None, "error": "forbidden"}
    except UsernameNotOccupied:
        return {"success": False, "pyro_message": None, "error": "chat_not_found"}
    except MsgIdInvalid:
        return {"success": False, "pyro_message": None, "error": "not_found"}
    except Exception as e:
        logger.error("fetch_message_via_user error: %s", e, exc_info=True)
        return {"success": False, "pyro_message": None, "error": f"unexpected: {e}"}


async def _raw_fetch_fallback(chat_id: str, message_id: int) -> "PyroMessage | None":
    """
    Use Pyrogram's raw Telegram API (invoke) to fetch the message, bypassing
    the high-level parser. Re-parses the raw response into a Pyrogram Message.
    This helps when Pyrogram's high-level get_messages fails on newer message types.
    """
    try:
        peer = await _user_client.resolve_peer(chat_id)
        input_msg_id = pyro_raw.types.InputMessageID(id=message_id)

        if isinstance(peer, pyro_raw.types.InputPeerChannel):
            r = await _user_client.invoke(
                pyro_raw.functions.channels.GetMessages(
                    channel=pyro_raw.types.InputChannel(
                        channel_id=peer.channel_id,
                        access_hash=peer.access_hash,
                    ),
                    id=[input_msg_id],
                )
            )
        else:
            r = await _user_client.invoke(
                pyro_raw.functions.messages.GetMessages(id=[input_msg_id])
            )

        if not r.messages:
            logger.warning("Raw API: empty response for id=%s", message_id)
            return None

        raw_msg = r.messages[0]
        logger.info(
            "Raw API: id=%s type=%s media=%s has_msg=%s entities=%d",
            message_id,
            type(raw_msg).__name__,
            type(getattr(raw_msg, "media", None)).__name__ if getattr(raw_msg, "media", None) else "None",
            bool(getattr(raw_msg, "message", "")),
            len(getattr(raw_msg, "entities", []) or []),
        )
        if isinstance(raw_msg, pyro_raw.types.MessageEmpty):
            logger.warning(
                "Raw API returned MessageEmpty for id=%s — message deleted, "
                "or account lacks access to view content (not a real channel member?)",
                message_id,
            )
            return None

        raw_text = getattr(raw_msg, "message", "") or ""

        # Extract URLs from message entities if raw_text is empty
        if not raw_text:
            entities = getattr(raw_msg, "entities", None) or []
            urls = []
            for ent in entities:
                url = getattr(ent, "url", None)
                if url:
                    urls.append(url)
            if urls:
                raw_text = "\n".join(urls)

        users = {u.id: u for u in r.users}
        chats = {c.id: c for c in r.chats}

        parsed: PyroMessage = await PyroMessage._parse(
            _user_client, raw_msg, users, chats
        )

        # Inject raw text if parsed message has no readable content
        if not _msg_has_content(parsed) and raw_text:
            parsed.text = raw_text

        # Inject web_page URL if it exists in raw but not parsed
        if not _msg_has_content(parsed):
            raw_media = getattr(raw_msg, "media", None)
            if raw_media is not None:
                # Extract any URL from the web page object
                web_url = getattr(getattr(raw_media, "webpage", None), "url", None)
                if web_url:
                    parsed.text = web_url

        # Attach raw_msg so the delivery layer can attempt direct raw download
        # when high-level parsing failed but raw media is present.
        try:
            parsed._raw_msg = raw_msg
        except Exception:
            pass

        return parsed

    except Exception as e:
        logger.debug("Raw API fallback error: %s", e)
        return None


async def _history_fetch_fallback(chat_id: str, message_id: int) -> "PyroMessage | None":
    """
    Fetch via get_chat_history (messages.GetHistory API) instead of get_messages
    (channels.GetMessages). Uses a different code path that sometimes returns full
    media info when the other fails.
    """
    try:
        async for msg in _user_client.get_chat_history(
            chat_id, limit=5, offset_id=message_id + 1
        ):
            if msg.id == message_id:
                return msg
            if msg.id < message_id:
                break
        return None
    except Exception as e:
        logger.debug("History fallback error: %s", e)
        return None


async def _forward_fetch_fallback(chat_id: str, message_id: int) -> "PyroMessage | None":
    """
    Forward the message to Saved Messages (owner's 'me' chat), then retrieve
    the forwarded copy which Pyrogram will fully parse, then delete it.
    This works around Pyrogram's inability to parse newer media types directly.
    """
    forwarded_id: int | None = None
    try:
        fwd = await _user_client.forward_messages(
            chat_id="me",
            from_chat_id=chat_id,
            message_ids=message_id,
        )
        # forward_messages returns a Message or list of Messages
        fwd_msg: PyroMessage = fwd[0] if isinstance(fwd, list) else fwd
        if fwd_msg is None or fwd_msg.empty:
            return None

        forwarded_id = fwd_msg.id
        logger.info("Forwarded to Saved Messages as id=%s", forwarded_id)

        if _msg_has_content(fwd_msg):
            return fwd_msg

        # Some media still might need a fresh get_messages call
        refreshed: PyroMessage = await _user_client.get_messages(
            chat_id="me",
            message_ids=forwarded_id,
        )
        if refreshed and not refreshed.empty and _msg_has_content(refreshed):
            return refreshed

        return fwd_msg  # return whatever we have even if still partial

    except Exception as e:
        logger.debug("Forward fallback error: %s", e)
        return None
    finally:
        # Always clean up the forwarded copy from Saved Messages
        if forwarded_id is not None:
            try:
                await _user_client.delete_messages("me", forwarded_id)
                logger.info("Deleted fallback message id=%s from Saved Messages", forwarded_id)
            except Exception as del_err:
                logger.warning("Could not delete fallback message: %s", del_err)


async def fetch_media_group_via_user(chat_id: str, message_id: int) -> dict:
    """
    Fetch all messages belonging to the same media group (album).
    Returns {"success": True, "messages": [...]} on success.
    Falls back gracefully if the message is not part of a group.
    """
    if _user_client is None or not _user_client.is_connected:
        return {"success": False, "messages": None, "error": "not_logged_in"}
    try:
        messages = await _user_client.get_media_group(chat_id, message_id)
        logger.info("Media group fetched: %d messages for id=%s", len(messages), message_id)
        return {"success": True, "messages": list(messages), "error": None}
    except Exception as e:
        logger.debug("get_media_group failed for id=%s: %s", message_id, e)
        return {"success": False, "messages": None, "error": str(e)}


async def download_media_bytes(pyro_message: PyroMessage) -> BytesIO | None:
    if _user_client is None:
        return None

    async def _try(target) -> BytesIO | None:
        try:
            result = await _user_client.download_media(target, in_memory=True)
        except _AUTH_ERRORS as e:
            logger.error("Session expired during download: %s — clearing.", e)
            _clear_session()
            return None
        except Exception as e:
            logger.debug("download attempt failed for %s: %s", type(target).__name__, e)
            return None
        if result is None:
            return None
        if isinstance(result, BytesIO):
            result.seek(0)
            return result
        if isinstance(result, (bytes, bytearray)):
            return BytesIO(result)
        return None

    # 1) Standard parsed-message download
    buf = await _try(pyro_message)
    if buf is not None:
        return buf

    # 2) If we attached the raw message (from _raw_fetch_fallback), try it
    raw_msg = getattr(pyro_message, "_raw_msg", None)
    if raw_msg is not None:
        buf = await _try(raw_msg)
        if buf is not None:
            logger.info("Download via raw message succeeded for id=%s", pyro_message.id)
            return buf
        # 3) Try raw_msg.media object directly (Photo/Document/etc.)
        raw_media = getattr(raw_msg, "media", None)
        if raw_media is not None:
            buf = await _try(raw_media)
            if buf is not None:
                logger.info("Download via raw media object succeeded for id=%s", pyro_message.id)
                return buf
            # 4) Drill into media.photo / media.document
            for attr in ("photo", "document", "video", "audio"):
                inner = getattr(raw_media, attr, None)
                if inner is not None:
                    buf = await _try(inner)
                    if buf is not None:
                        logger.info(
                            "Download via raw media.%s succeeded for id=%s",
                            attr, pyro_message.id,
                        )
                        return buf
    return None


def describe_message(msg: PyroMessage) -> str:
    """Build a debug description of a message — useful for diagnosing
    'undeliverable' edge cases."""
    parts = [f"id={msg.id}"]
    for f in ("media", "service", "media_group_id"):
        v = getattr(msg, f, None)
        if v:
            parts.append(f"{f}={str(v)[:40]}")
    flags = []
    for f in ("photo", "video", "document", "audio", "voice", "video_note",
              "sticker", "animation", "contact", "location", "venue", "poll",
              "dice", "game", "web_page", "story", "giveaway", "paid_media"):
        if getattr(msg, f, None):
            flags.append(f)
    if flags:
        parts.append("has=[" + ",".join(flags) + "]")
    if getattr(msg, "text", None):
        parts.append(f"text_len={len(msg.text)}")
    if getattr(msg, "caption", None):
        parts.append(f"cap_len={len(msg.caption)}")
    if getattr(msg, "entities", None):
        parts.append(f"entities={len(msg.entities)}")
    rr = getattr(msg, "restriction_reason", None)
    if rr:
        parts.append(f"restricted={rr}")
    raw_msg = getattr(msg, "_raw_msg", None)
    if raw_msg is not None:
        rm = getattr(raw_msg, "media", None)
        if rm is not None:
            parts.append(f"raw_media={type(rm).__name__}")
        else:
            parts.append("raw_media=None")
    return " ".join(parts)
