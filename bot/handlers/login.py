import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from bot.config import OWNER_ID
from bot import user_client as uc

logger = logging.getLogger(__name__)
router = Router()


class LoginState(StatesGroup):
    waiting_phone = State()
    waiting_code = State()
    waiting_password = State()


def owner_only(message: Message) -> bool:
    return message.from_user is not None and message.from_user.id == OWNER_ID


@router.message(Command("login"))
async def cmd_login(message: Message, state: FSMContext):
    if not owner_only(message):
        await message.answer("⛔ This command is only for the bot owner.")
        return

    if uc.is_logged_in():
        await message.answer("✅ Already logged in. User client is active.")
        return

    await state.clear()
    await message.answer(
        "🔐 <b>Login to your Telegram account</b>\n\n"
        "Send your phone number in international format:\n"
        "<code>+923001234567</code>",
        parse_mode="HTML",
    )
    await state.set_state(LoginState.waiting_phone)


@router.message(Command("logout"))
async def cmd_logout(message: Message, state: FSMContext):
    if not owner_only(message):
        await message.answer("⛔ This command is only for the bot owner.")
        return

    await uc.stop_user_client()
    import os
    from bot.config import SESSION_FILE
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)
    await state.clear()
    await message.answer("✅ Logged out. Session deleted.")


@router.message(Command("status"))
async def cmd_status(message: Message):
    if not owner_only(message):
        await message.answer("⛔ This command is only for the bot owner.")
        return

    if uc.is_logged_in():
        client = uc.get_user_client()
        try:
            me = await client.get_me()
            await message.answer(
                f"✅ <b>User client is active</b>\n"
                f"Logged in as: <b>{me.first_name}</b> (@{me.username or 'N/A'})\n"
                f"User ID: <code>{me.id}</code>",
                parse_mode="HTML",
            )
        except Exception:
            await message.answer("⚠️ User client connected but could not get account info.")
    else:
        await message.answer(
            "❌ <b>User client is not active.</b>\nUse /login to authenticate.",
            parse_mode="HTML",
        )


async def _send_code_and_advance(message: Message, state: FSMContext, phone: str):
    """Helper: request OTP, save state, advance FSM."""
    status = await message.answer("⏳ Sending verification code...")
    result = await uc.login_send_code(phone)
    try:
        await status.delete()
    except Exception:
        pass

    if not result["success"]:
        err = result["error"]
        if err.startswith("flood_wait:"):
            secs = err.split(":")[1]
            await message.answer(
                f"⚠️ Too many requests. Please wait <b>{secs}</b> seconds and try /login again.",
                parse_mode="HTML",
            )
        else:
            await message.answer(
                f"❌ Failed to send code: <code>{err}</code>\n\nPlease try /login again.",
                parse_mode="HTML",
            )
        await state.clear()
        return False

    await state.update_data(phone=phone, phone_code_hash=result["phone_code_hash"])
    await state.set_state(LoginState.waiting_code)
    await message.answer(
        "✅ <b>Code sent!</b> Enter the OTP you received on Telegram:\n"
        "<i>(Digits only, e.g. <code>12345</code>)</i>\n\n"
        "Tip: Send /resend if you need a new code.",
        parse_mode="HTML",
    )
    return True


@router.message(LoginState.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    if not owner_only(message):
        return

    phone = (message.text or "").strip()
    if not phone.startswith("+"):
        await message.answer(
            "⚠️ Include the country code, e.g. <code>+923001234567</code>",
            parse_mode="HTML",
        )
        return

    await _send_code_and_advance(message, state, phone)


@router.message(Command("resend"), LoginState.waiting_code)
async def resend_code(message: Message, state: FSMContext):
    """Let owner request a fresh OTP without starting over."""
    if not owner_only(message):
        return

    data = await state.get_data()
    phone = data.get("phone")
    if not phone:
        await message.answer("No active login session. Please /login again.")
        await state.clear()
        return

    await _send_code_and_advance(message, state, phone)


@router.message(LoginState.waiting_code)
async def process_code(message: Message, state: FSMContext):
    if not owner_only(message):
        return

    code = (message.text or "").strip().replace(" ", "")
    data = await state.get_data()
    phone = data.get("phone")
    phone_code_hash = data.get("phone_code_hash")

    result = await uc.login_sign_in(phone, code, phone_code_hash)

    if result.get("needs_2fa"):
        await state.set_state(LoginState.waiting_password)
        await message.answer("🔑 Two-factor authentication is enabled.\nSend your 2FA password:")
        return

    if not result["success"]:
        err = result["error"]
        if err == "invalid_code":
            await message.answer(
                "❌ <b>Invalid code.</b> Please check and try again, or /resend for a new one.",
                parse_mode="HTML",
            )
            # Stay in waiting_code state so they can retry
            return
        elif err == "expired_code":
            await message.answer("⏰ Code expired. Sending a fresh code...")
            await _send_code_and_advance(message, state, phone)
            return
        elif err == "session_lost":
            await message.answer("⚠️ Login session was lost. Please try /login again.")
            await state.clear()
            return
        else:
            await message.answer(
                f"❌ Sign-in failed: <code>{err}</code>\n\nPlease try /login again.",
                parse_mode="HTML",
            )
            await state.clear()
            return

    await state.clear()
    await uc.stop_user_client()
    ok = await uc.start_user_client()
    if ok:
        await message.answer(
            "✅ <b>Successfully logged in!</b>\n\n"
            "You can now send any Telegram post link to fetch its content.",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "⚠️ Login succeeded but client failed to start. Please try /login again.",
            parse_mode="HTML",
        )


@router.message(LoginState.waiting_password)
async def process_password(message: Message, state: FSMContext):
    if not owner_only(message):
        return

    password = (message.text or "").strip()
    result = await uc.login_check_password(password)

    if not result["success"]:
        await message.answer(
            f"❌ Wrong password: <code>{result['error']}</code>\n\nTry again or /login to restart.",
            parse_mode="HTML",
        )
        await state.clear()
        return

    await state.clear()
    await uc.stop_user_client()
    ok = await uc.start_user_client()
    if ok:
        await message.answer(
            "✅ <b>Successfully logged in!</b>\n\n"
            "You can now send any Telegram post link to fetch its content.",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "⚠️ Login succeeded but client failed to start. Please try /login again.",
            parse_mode="HTML",
        )
