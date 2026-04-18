import logging
import re
from html import escape
from io import BytesIO

from aiogram import Bot
from aiogram.types import (
    BufferedInputFile,
    InputMediaPhoto,
    InputMediaVideo,
    InputMediaDocument,
    InputMediaAudio,
)
from pyrogram.types import Message as PyroMessage
from pyrogram.enums import MessageMediaType

from bot import user_client as uc

logger = logging.getLogger(__name__)

_MEDIA_GROUP_CHUNK = 10


# Telegram Bot API HTML parser only accepts a small whitelist of tags.
# Pyrofork emits `<emoji id="…">😀</emoji>` for custom (premium) emoji entities,
# which the Bot API rejects with `Unsupported start tag "emoji"`.
# Per user preference: SKIP these custom emojis — drop the tag but keep the
# inner unicode fallback character (e.g. 😀) so the message text stays readable.
_EMOJI_FULL_TAG_RE = re.compile(
    r"<emoji\b[^>]*>(?P<inner>.*?)</emoji>",
    re.DOTALL | re.IGNORECASE,
)
_EMOJI_LEFTOVER_RE = re.compile(r"</?emoji\b[^>]*>", re.IGNORECASE)


def _sanitize_bot_html(html_text: str) -> str:
    """Strip unsupported `<emoji>` tags so Telegram Bot API can parse the HTML."""
    if not html_text:
        return html_text
    # Drop the wrapper tags, keep the inner fallback unicode emoji.
    html_text = _EMOJI_FULL_TAG_RE.sub(lambda m: m.group("inner"), html_text)
    # Safety net: remove any malformed/leftover <emoji …> openers or closers.
    html_text = _EMOJI_LEFTOVER_RE.sub("", html_text)
    return html_text


def _html(field) -> str | None:
    """Return HTML-formatted string for a Pyrogram Str field (text or caption)."""
    if not field:
        return None
    html_text = getattr(field, "html", None)
    if html_text is None:
        from html import escape as _esc
        html_text = _esc(str(field))
    html_text = _sanitize_bot_html(html_text)
    return html_text or None


async def fetch_and_deliver(
    bot: Bot,
    source_chat_id: str,
    message_id: int,
    destination_chat_id: int,
) -> dict:
    if not uc.is_logged_in():
        return {"success": False, "error": "not_logged_in"}

    result = await uc.fetch_message_via_user(source_chat_id, message_id)
    if not result["success"]:
        return {"success": False, "error": result["error"]}

    msg: PyroMessage = result["pyro_message"]

    logger.info(
        "Delivering — id=%s media=%s service=%s text=%r caption=%r "
        "photo=%s video=%s document=%s audio=%s webpage=%s media_group=%s",
        msg.id,
        msg.media,
        msg.service,
        (msg.text or "")[:80],
        (msg.caption or "")[:80],
        bool(msg.photo),
        bool(msg.video),
        bool(msg.document),
        bool(msg.audio),
        bool(getattr(msg, "web_page", None)),
        msg.media_group_id,
    )

    # ── Media group (album) ───────────────────────────────────────────────────
    if msg.media_group_id:
        group_result = await uc.fetch_media_group_via_user(source_chat_id, message_id)
        if group_result["success"] and len(group_result["messages"]) > 1:
            try:
                await _deliver_media_group(bot, group_result["messages"], destination_chat_id)
                return {"success": True, "error": None}
            except Exception as e:
                logger.error("Media group delivery error: %s", e, exc_info=True)
                return {"success": False, "error": f"delivery: {e}"}

    # ── Single message ────────────────────────────────────────────────────────
    try:
        await _deliver(
            bot, msg, destination_chat_id,
            source_chat_id=source_chat_id, source_message_id=message_id,
        )
        return {"success": True, "error": None}
    except Exception as e:
        logger.error("Delivery error: %s", e, exc_info=True)
        return {"success": False, "error": f"delivery: {e}"}


def _build_deeplink(source_chat_id: str, message_id: int) -> str | None:
    """Construct a `https://t.me/...` deep-link from chat_id + message_id."""
    if not source_chat_id:
        return None
    s = str(source_chat_id).strip()
    if s.startswith("@"):
        return f"https://t.me/{s[1:]}/{message_id}"
    if s.startswith("-100"):
        return f"https://t.me/c/{s[4:]}/{message_id}"
    if s.lstrip("-").isdigit() and s.startswith("-"):
        return f"https://t.me/c/{s.lstrip('-')}/{message_id}"
    if s.startswith("https://t.me/") or s.startswith("t.me/"):
        return s
    return f"https://t.me/{s}/{message_id}"


def _summarize_unsupported(raw_media_name: str) -> str | None:
    """Friendly explanation for known unsupported raw-media types."""
    table = {
        "MessageMediaUnsupported": (
            "📵 <b>Unsupported media</b>\n"
            "Telegram client is media type ko parse nahi kar sakta "
            "(library outdated ya bilkul naya format)."
        ),
        "MessageMediaStory":     "📖 <b>Story post</b> — Telegram Stories abhi forward nahi ho sakti.",
        "MessageMediaPaidMedia": "💰 <b>Paid media</b> — yeh post stars ke saath unlock hoti hai.",
        "MessageMediaGiveaway":  "🎁 <b>Giveaway post</b> — fetch nahi ho sakti, link se khol kar dekho.",
        "MessageMediaGiveawayResults": "🏆 <b>Giveaway results</b> post — link se khol kar dekho.",
        "MessageMediaInvoice":   "🧾 <b>Invoice / Payment</b> post — direct fetch unsupported.",
    }
    return table.get(raw_media_name)


async def _deliver_media_group(bot: Bot, messages: list[PyroMessage], chat_id: int):
    """Send a Pyrogram media group (album) to a chat."""
    media_items = []
    caption_assigned = False

    for msg in messages:
        caption_html = _html(msg.caption)
        item_caption = caption_html if (caption_html and not caption_assigned) else None
        if item_caption:
            caption_assigned = True

        buf = await _download(msg)
        if buf is None:
            logger.warning("Skipping group item id=%s — download failed", msg.id)
            continue

        pm = "HTML" if item_caption else None

        if msg.photo or msg.media == MessageMediaType.PHOTO:
            media_items.append(InputMediaPhoto(
                media=BufferedInputFile(buf.read(), "photo.jpg"),
                caption=item_caption,
                parse_mode=pm,
            ))
        elif msg.video or msg.media == MessageMediaType.VIDEO:
            v = msg.video
            media_items.append(InputMediaVideo(
                media=BufferedInputFile(buf.read(), getattr(v, "file_name", None) or "video.mp4"),
                caption=item_caption,
                parse_mode=pm,
                duration=getattr(v, "duration", None),
                width=getattr(v, "width", None),
                height=getattr(v, "height", None),
            ))
        elif msg.document or msg.media == MessageMediaType.DOCUMENT:
            fn = getattr(msg.document, "file_name", None) or "file"
            media_items.append(InputMediaDocument(
                media=BufferedInputFile(buf.read(), fn),
                caption=item_caption,
                parse_mode=pm,
            ))
        elif msg.audio or msg.media == MessageMediaType.AUDIO:
            a = msg.audio
            media_items.append(InputMediaAudio(
                media=BufferedInputFile(buf.read(), getattr(a, "file_name", None) or "audio.mp3"),
                caption=item_caption,
                parse_mode=pm,
                duration=getattr(a, "duration", None),
                performer=getattr(a, "performer", None),
                title=getattr(a, "title", None),
            ))

    if not media_items:
        raise Exception("All media downloads in the group failed")

    for i in range(0, len(media_items), _MEDIA_GROUP_CHUNK):
        await bot.send_media_group(chat_id, media=media_items[i:i + _MEDIA_GROUP_CHUNK])


async def _deliver(
    bot: Bot,
    msg: PyroMessage,
    chat_id: int,
    *,
    source_chat_id: str | None = None,
    source_message_id: int | None = None,
):
    """Send a single Pyrogram message to a chat."""

    # ── Service messages ──────────────────────────────────────────────────────
    if msg.service is not None:
        service_name = str(msg.service).replace("MessageService.", "")
        await bot.send_message(
            chat_id,
            f"ℹ️ <i>Service message ({escape(service_name)}).</i>",
            parse_mode="HTML",
        )
        return

    caption_html = _html(msg.caption)

    # ── Photo ─────────────────────────────────────────────────────────────────
    if msg.photo or msg.media == MessageMediaType.PHOTO:
        buf = await _download(msg)
        if buf:
            await bot.send_photo(
                chat_id,
                photo=BufferedInputFile(buf.read(), filename="photo.jpg"),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
            )
            return

    # ── Video ─────────────────────────────────────────────────────────────────
    if msg.video or msg.media == MessageMediaType.VIDEO:
        buf = await _download(msg)
        if buf:
            v = msg.video
            await bot.send_video(
                chat_id,
                video=BufferedInputFile(buf.read(), filename=getattr(v, "file_name", None) or "video.mp4"),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
                duration=getattr(v, "duration", None),
                width=getattr(v, "width", None),
                height=getattr(v, "height", None),
            )
            return

    # ── Document ──────────────────────────────────────────────────────────────
    if msg.document or msg.media == MessageMediaType.DOCUMENT:
        buf = await _download(msg)
        if buf:
            fn = getattr(msg.document, "file_name", None) or "file"
            await bot.send_document(
                chat_id,
                document=BufferedInputFile(buf.read(), filename=fn),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
            )
            return

    # ── Audio ─────────────────────────────────────────────────────────────────
    if msg.audio or msg.media == MessageMediaType.AUDIO:
        buf = await _download(msg)
        if buf:
            a = msg.audio
            await bot.send_audio(
                chat_id,
                audio=BufferedInputFile(buf.read(), filename=getattr(a, "file_name", None) or "audio.mp3"),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
                duration=getattr(a, "duration", None),
                performer=getattr(a, "performer", None),
                title=getattr(a, "title", None),
            )
            return

    # ── Voice ─────────────────────────────────────────────────────────────────
    if msg.voice or msg.media == MessageMediaType.VOICE:
        buf = await _download(msg)
        if buf:
            await bot.send_voice(
                chat_id,
                voice=BufferedInputFile(buf.read(), filename="voice.ogg"),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
                duration=getattr(msg.voice, "duration", None),
            )
            return

    # ── Video Note ────────────────────────────────────────────────────────────
    if msg.video_note or msg.media == MessageMediaType.VIDEO_NOTE:
        buf = await _download(msg)
        if buf:
            vn = msg.video_note
            await bot.send_video_note(
                chat_id,
                video_note=BufferedInputFile(buf.read(), filename="video_note.mp4"),
                duration=getattr(vn, "duration", None),
                length=getattr(vn, "length", None),
            )
            return

    # ── Sticker ───────────────────────────────────────────────────────────────
    if msg.sticker or msg.media == MessageMediaType.STICKER:
        buf = await _download(msg)
        if buf:
            s = msg.sticker
            is_anim = getattr(s, "is_animated", False)
            is_vid  = getattr(s, "is_video", False)
            ext = ".tgs" if is_anim else (".webm" if is_vid else ".webp")
            await bot.send_sticker(
                chat_id,
                sticker=BufferedInputFile(buf.read(), filename=f"sticker{ext}"),
            )
            return

    # ── Animation / GIF ───────────────────────────────────────────────────────
    if msg.animation or msg.media == MessageMediaType.ANIMATION:
        buf = await _download(msg)
        if buf:
            a = msg.animation
            await bot.send_animation(
                chat_id,
                animation=BufferedInputFile(buf.read(), filename=getattr(a, "file_name", None) or "animation.mp4"),
                caption=caption_html,
                parse_mode="HTML" if caption_html else None,
                duration=getattr(a, "duration", None),
                width=getattr(a, "width", None),
                height=getattr(a, "height", None),
            )
            return

    # ── Poll ──────────────────────────────────────────────────────────────────
    if msg.poll or msg.media == MessageMediaType.POLL:
        if msg.poll:
            poll = msg.poll
            options_text = "\n".join(f"  ⚪ {escape(o.text)}" for o in poll.options)
            poll_type = "Quiz" if poll.is_quiz else "Poll"
            await bot.send_message(
                chat_id,
                f"📊 <b>{poll_type}:</b> {escape(poll.question)}\n\n{options_text}",
                parse_mode="HTML",
            )
            return

    # ── Dice / Game ───────────────────────────────────────────────────────────
    if msg.dice or msg.media == MessageMediaType.DICE:
        if msg.dice:
            await bot.send_message(
                chat_id,
                f"🎲 <b>Dice:</b> {escape(str(msg.dice.emoji))} → <b>{msg.dice.value}</b>",
                parse_mode="HTML",
            )
            return

    # ── Contact ───────────────────────────────────────────────────────────────
    if msg.contact or msg.media == MessageMediaType.CONTACT:
        if msg.contact:
            c = msg.contact
            name = f"{c.first_name or ''} {c.last_name or ''}".strip()
            phone = c.phone_number or ""
            await bot.send_message(
                chat_id,
                f"👤 <b>Contact:</b> {escape(name)}\n📞 {escape(phone)}",
                parse_mode="HTML",
            )
            return

    # ── Location ──────────────────────────────────────────────────────────────
    if msg.location or msg.media == MessageMediaType.LOCATION:
        if msg.location:
            await bot.send_location(chat_id, latitude=msg.location.latitude, longitude=msg.location.longitude)
            return

    # ── Venue ─────────────────────────────────────────────────────────────────
    if msg.venue or msg.media == MessageMediaType.VENUE:
        if msg.venue:
            v = msg.venue
            await bot.send_venue(
                chat_id,
                latitude=v.location.latitude,
                longitude=v.location.longitude,
                title=v.title,
                address=v.address,
            )
            return

    # ── Web Page (link preview) ───────────────────────────────────────────────
    # Web page messages have text + an embedded preview — send text with preview.
    # Note: pyrofork 2.3.69+ removed `MessageMediaType.WEB_PAGE` enum member;
    # access it safely via getattr and also check the .name string of the
    # actual media value, plus the truthy `web_page` attribute.
    web_page = getattr(msg, "web_page", None)
    _media = getattr(msg, "media", None)
    _media_name = getattr(_media, "name", None) if _media is not None else None
    _wp_enum = getattr(MessageMediaType, "WEB_PAGE", None)
    is_web_page = (
        bool(web_page)
        or (_media_name == "WEB_PAGE")
        or (_wp_enum is not None and _media == _wp_enum)
    )
    if is_web_page:
        text_html = _html(msg.text) or caption_html
        # If no text, fall back to the web_page URL itself
        if not text_html and web_page:
            wp_url = getattr(web_page, "url", None) or getattr(web_page, "display_url", None)
            if wp_url:
                text_html = escape(wp_url)
        if text_html:
            await bot.send_message(chat_id, text_html, parse_mode="HTML",
                                   disable_web_page_preview=False)
            return

    # ── Plain text ────────────────────────────────────────────────────────────
    text_html = _html(msg.text) or caption_html
    if text_html:
        await bot.send_message(chat_id, text_html, parse_mode="HTML")
        return

    # ── Unknown type — try download as document fallback ─────────────────────
    media_type_str = str(msg.media) if msg.media else "none"
    logger.warning("Unknown type — media=%s id=%s — trying raw download", media_type_str, msg.id)

    try:
        buf = await _download(msg)
        if buf:
            content = buf.read()
            if content:
                await bot.send_document(
                    chat_id,
                    document=BufferedInputFile(content, filename="file"),
                    caption=caption_html or f"📎 <i>Type: {escape(media_type_str)}</i>",
                    parse_mode="HTML",
                )
                return
    except Exception as e:
        logger.warning("Raw download fallback failed: %s", e)

    # ── Truly undeliverable — friendly text fallback (Tier 4) ────────────────
    diag = uc.describe_message(msg)
    logger.warning("Undeliverable message — %s", diag)

    # Identify the raw media class (from _raw_msg attached by raw fallback)
    raw_msg = getattr(msg, "_raw_msg", None)
    raw_media = getattr(raw_msg, "media", None) if raw_msg is not None else None
    raw_media_name = type(raw_media).__name__ if raw_media is not None else ""

    summary = _summarize_unsupported(raw_media_name)
    deeplink = _build_deeplink(source_chat_id or "", source_message_id or msg.id)

    parts: list[str] = []
    if summary:
        parts.append(summary)
    else:
        parts.append("⚠️ <b>Post deliver nahi ho saki.</b>")
        parts.append(f"<code>type: {escape(media_type_str)}</code>")

    if deeplink:
        parts.append(f"\n🔗 <b>Direct link:</b>\n<a href=\"{escape(deeplink)}\">{escape(deeplink)}</a>")

    parts.append(f"\n<b>🔬 Diagnostic:</b>\n<code>{escape(diag)}</code>")

    await bot.send_message(
        chat_id,
        "\n".join(parts),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def _download(msg: PyroMessage) -> BytesIO | None:
    return await uc.download_media_bytes(msg)
