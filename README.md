<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,20,30&height=220&section=header&text=AUTO%20FETCHER%20BOT&fontSize=58&fontColor=fff&animation=twinkling&fontAlignY=38&desc=The%20Telegram%20Bot%20That%20Refuses%20to%20Say%20%22No%22&descAlignY=62&descSize=18" width="100%"/>

<br/>

### *One link in. The whole post out. No matter what.*

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Aiogram](https://img.shields.io/badge/Aiogram-3.7-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white)](https://aiogram.dev)
[![Pyrofork](https://img.shields.io/badge/Pyrofork-2.3.69-00B2FF?style=for-the-badge&logo=telegram&logoColor=white)](https://github.com/Mayuri-Chan/pyrofork)
[![Layer](https://img.shields.io/badge/MTProto-Layer_220-9B59B6?style=for-the-badge)](https://core.telegram.org/api/layers)
[![Production](https://img.shields.io/badge/Production-Battle_Tested-00C853?style=for-the-badge)](https://github.com)
[![License](https://img.shields.io/badge/License-MIT-F7DF1E?style=for-the-badge&logoColor=black)](LICENSE)

<br/>

> **You've been there.** Some channel locked its content. The "save" button is greyed out. The forward arrow is gone. You watch the post you _need_ — and you can't take a single byte of it with you.
>
> **This bot is the answer.**
>
> Send the link. Get the post. Pictures, videos, albums, documents — even from channels that swore you couldn't have them.

<br/>

[**🔥 Why This Bot**](#-why-this-bot) · [**⚡ One-Click Deploy**](#-deploy-in-60-seconds) · [**📋 Commands**](#-command-reference) · [**🛡️ Battle-Tested**](#%EF%B8%8F-the-war-stories--why-it-just-works)

</div>

---

## 🔥 Why This Bot?

<div align="center">

| | Vanilla Forwarder | **AUTO FETCHER** |
|---|:---:|:---:|
| Public channels | ✅ | ✅ |
| **Private channels** *(you're a member of)* | ❌ | ✅ |
| **"Content protection" enabled channels** | ❌ | ✅ |
| **Custom (premium) emojis** in text | ❌ Crashes | ✅ Auto-fallback |
| **Telegram's new 2025+ channel IDs** *(beyond 2³¹)* | ❌ Crashes | ✅ Patched |
| **Pyrofork (Layer 220)** — latest TL schema | ❌ Old pyrogram | ✅ Latest |
| Bulk fetch (20 links at once) | ❌ | ✅ |
| Forwards stripped to look like _your_ post | ❌ | ✅ |
| One-command deploy + zero-touch updates | ❌ | ✅ |
| Sudo users (multi-user without sharing keys) | ❌ | ✅ |
| Auto-restart on crash via systemd | ❌ | ✅ |
| Live stats, uptime, success-rate dashboard | ❌ | ✅ |

</div>

---

## ✨ What You Get

```
You:    https://t.me/c/1234567890/63
Bot:    📸 [original photo]
        👉 Klīng AI 👈 3x Done
        Pin point location: …
        Backup: https://t.me/+VqnhevkCBTM2Z
```

That's it. **No watermarks. No "via @bot" footer. No "forwarded from" tag.** The post arrives like _you_ posted it.

---

## 🌟 Feature Matrix

| | |
|---|---|
| 🔗 **Link Fetching** | Paste any `t.me/...` or `t.me/c/...` link → instant delivery |
| 🔒 **Private Channels** | Fetch from any private channel your account is a member of |
| 🛡️ **Protection Bypass** | 4-tier fallback: parsed → raw_msg → raw media object → drilled raw bytes |
| 📸 **All Media Types** | Photos, videos, GIFs, documents, audio, voice, stickers, video notes |
| 📦 **Albums / Media Groups** | Reassembled into the original 2-10 item gallery, captions intact |
| 🎯 **Bulk Mode** | Send up to 20 links at once — sequenced, rate-limit-safe |
| ↩️ **Forward → Fetch** | Forward any post to the bot — original auto-resolved |
| 🙈 **Forward Cover** | "Forwarded from" tag stripped, posted under your identity |
| 😀 **Smart Emoji Handling** | Custom premium emojis auto-fall-back to standard unicode — _no crashes_ |
| 👥 **Sudo Users** | Grant access to friends without sharing your owner powers |
| 💾 **Persistent Sudo** | Runtime additions saved to disk — survive every restart |
| 🔁 **Auto-Restart** | systemd service auto-recovers from any crash |
| 🚀 **One-Command Deploy** | `python deploy.py "msg"` → tar + scp + venv install + service restart |
| 📊 **Live Dashboard** | `/status` shows uptime, RAM, success rate, current load |

---

## ⚡ Deploy in 60 Seconds

### Option 1 — From your dev machine (recommended)

```bash
# After editing code locally:
python tg-post-fetcher/deploy.py "your commit message"
```

The deploy script does **everything** end-to-end:

1. ✅ Tars your local code
2. ✅ SCPs it to the production server
3. ✅ Extracts into `/root/TG-POST-FETCHER-BOT/`
4. ✅ Installs/upgrades deps **into the service venv** *(critical!)*
5. ✅ Auto-removes legacy pyrogram, installs pyrofork
6. ✅ Verifies installed package versions
7. ✅ `systemctl restart tgbot`
8. ✅ Tails the logs so you can watch it boot live

### Option 2 — Fresh EC2 setup (one-time)

```bash
git clone https://github.com/yourusername/TG-POST-FETCHER-BOT.git
cd TG-POST-FETCHER-BOT
chmod +x setup.sh && ./setup.sh
```

Setup wizard will:
- Update the OS, install Python 3.10+
- Walk you through every secret with inline instructions
- Generate a secure `.env`
- Create the `tgbot.service` systemd unit (auto-restart on crash)
- Start the bot immediately

---

## 📋 Command Reference

### 💬 General — Anyone allowed

| Command | Alias | What it does |
|---------|-------|--------------|
| `/start` | — | Welcome screen |
| `/help` | `/h` | Full usage guide with examples |
| `/ping` | `/p` | Round-trip latency in ms |
| `/status` | `/st` | Live uptime, RAM, version, success rate |
| `/stats` | `/sa` | Lifetime fetch counters |

### 👑 Owner-Only

| Command | Alias | What it does |
|---------|-------|--------------|
| `/login` | — | Connect your Telegram account (OTP + 2FA flow) |
| `/logout` | — | Disconnect & wipe the session string |
| `/restart` | `/rs` | Soft restart without losing state |
| `/shutdown` | `/sd` | Graceful shutdown |

### 👥 Sudo — Owner manages

| Command | Alias | What it does |
|---------|-------|--------------|
| `/addsudo <id[,id,...]>` | `/ads` | Grant access to one or many users |
| `/delsudo <id[,id,...]>` | `/rms` | Revoke access |
| `/sudousers` | `/slist` | List everyone with access |

```bash
/ads 111,222,333         # add three users in one shot
/rms 222                 # revoke just one
```

---

## 📎 Supported Link Formats

```
https://t.me/channelname/123          ← Public channels
https://t.me/c/1234567890/123         ← Private channels (numeric ID)
https://telegram.me/channelname/123   ← Alternative domain
```

> 💡 **Pro tip:** You don't even need to copy-paste a link. Just _forward_ any channel post directly to the bot — it auto-extracts the source, fetches the original, and strips the "forwarded from" tag. Magic.

---

## 🛡️ The War Stories — Why It "Just Works"

This bot wasn't built in a vacuum. Every "obvious" feature is the scar of a real problem we hunted, debugged on production, and crushed:

### 🐉 The MessageMediaUnsupported Boss
**Problem:** Old pyrogram couldn't decode media types added in Telegram's newer TL layers — every modern channel post returned `MessageMediaUnsupported`.
**Fix:** Migrated to **pyrofork 2.3.69** (drop-in pyrogram replacement, MTProto Layer 220). Deploy script auto-uninstalls pyrogram from the venv first to avoid namespace collision.

### 🌌 Telegram's 2025+ Channel ID Expansion
**Problem:** Telegram quietly rolled out channel IDs beyond 2³¹ (e.g. `-1003867849928`). Pyrofork's `get_peer_type()` had a hardcoded range check → `ValueError: Peer id invalid` on every incoming update → asyncio task spam.
**Fix:** Surgical monkey-patch at startup replaces `get_peer_type` with a permissive structural check (`-100*` → channel). Constants bumped to int64 range. **Zero spam, zero dropped updates.**

### 🪤 The Venv Trap
**Problem:** First deploy script installed deps into system Python — but the systemd service runs from `venv/bin/python`. Result: pyrofork "installed" but the venv silently kept the old pyrogram → bug "fix" did nothing.
**Fix:** Deploy script now explicitly uses `venv/bin/pip` and prints installed versions for verification. **Trust, but verify — every deploy.**

### 🛟 The 4-Tier Media Lifeline
**Problem:** Even with pyrofork, some protected-channel media wouldn't parse normally.
**Fix:** Built a 4-tier fallback in `download_media_bytes`:
1. Parsed `pyro_message.download_media()`
2. Raw `_raw_msg` from MTProto
3. Direct raw media object download
4. Drilled `raw.photo` / `raw.document` / `raw.video` / `raw.audio` bytes

Plus a **Tier-5 deep-link fallback** for the truly impossible (Stories / PaidMedia / Giveaways) — bot sends a friendly summary + `t.me/c/...` link so the user is never left empty-handed.

### 😀 The Custom Emoji Crash
**Problem:** Pyrofork emits `<emoji id="…">😀</emoji>` for premium emojis in HTML output. Telegram **Bot API rejects it**: `Bad Request: can't parse entities: Unsupported start tag "emoji"`. Every message with a custom emoji crashed.
**Fix:** `_sanitize_bot_html()` strips `<emoji>` wrappers but **keeps the inner unicode fallback character** — so the emoji still shows, just as standard unicode. No crashes, ever.

### ⚙️ The WEB_PAGE Enum Removal
**Problem:** Pyrofork 2.3.69 removed the `MessageMediaType.WEB_PAGE` enum member. Every link-with-preview message threw `AttributeError: WEB_PAGE`.
**Fix:** Forward-compatible detection using `getattr(...)` + `.name` string check — works on every pyrofork version, past, present, future.

> Each one of these would have been a silent failure in a less serious bot. Here, every single one was diagnosed from live production logs and patched with surgical precision. **That's the difference.**

---

## 🔐 Required Secrets

| Variable | How to get it |
|----------|---------------|
| `BOT_TOKEN` | [@BotFather](https://t.me/BotFather) → `/newbot` |
| `OWNER_ID` | [@userinfobot](https://t.me/userinfobot) |
| `TELEGRAM_API` | [my.telegram.org](https://my.telegram.org) → API development tools |
| `TELEGRAM_HASH` | Same page as above |
| `SESSION_STRING` | Run `python get_session.py` *(one-time)* — or use `/login` after boot |
| `BASE_URL` | *Optional* — your server's public URL for keep-alive pings |
| `SUDO_USERS` | *Optional* — comma-separated IDs, e.g. `"111,222,333"` |

> ⚠️ **`SESSION_STRING` is your Telegram account's master key.** Keep it secret. Never commit it. Never share it. The bot keeps it in `.env` (gitignored).

---

## 🔑 Generate SESSION_STRING (one-time)

```bash
pip install pyrofork tgcrypto       # local machine
python get_session.py
```

Follow the prompts:
- API ID + Hash from [my.telegram.org](https://my.telegram.org)
- Phone → OTP → 2FA password (if enabled)

Copy the printed string → set as `SESSION_STRING` in `.env` on the server.

---

## ⚙️ Server Management

```bash
sudo systemctl status tgbot          # is it alive?
sudo journalctl -u tgbot -f          # tail live logs
sudo systemctl restart tgbot         # poke it
sudo systemctl stop tgbot            # halt
```

---

## 👥 Sudo Users

Sudo users get **all fetch features** but no owner powers (`/restart`, `/shutdown`, `/login` stay locked).

Two ways to add:
- **Runtime** *(no restart)*: `/ads 123,456` — saved to `sudo_users.txt`, persistent across restarts.
- **Permanent** *(via env)*: `SUDO_USERS="111,222,333"` in `.env`.

---

## 📁 Project Layout

```
TG-POST-FETCHER-BOT/
├── main.py                      # Entry point + pyrofork peer-id patch
├── deploy.py                    # One-command deploy (tar → scp → venv install → restart)
├── push.py                      # Git push helper
├── get_session.py               # Generate SESSION_STRING locally
├── keep_alive.py                # Tiny HTTP server + self-ping
├── setup.sh                     # First-time EC2 bootstrap
├── requirements.txt             # pyrofork, aiogram, tgcrypto, ...
│
└── bot/
    ├── config.py                # Secrets loader, sudo persistence
    ├── stats.py                 # Uptime + counters
    ├── user_client.py           # Pyrofork user-account session
    │
    ├── handlers/
    │   ├── commands.py          # All bot commands + aliases
    │   ├── link_handler.py      # Link/forward → fetch dispatcher
    │   └── login.py             # OTP + 2FA login flow
    │
    ├── services/
    │   └── message_fetcher.py   # 4-tier delivery + emoji sanitizer
    │
    └── utils/
        └── link_parser.py       # t.me / telegram.me parser
```

---

## 🐛 Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| `BOT_TOKEN not set` | Missing in `.env` | Add it |
| `No session found` | First run | Use `/login` or set `SESSION_STRING` |
| `Session expired` | Re-auth required | Re-run `get_session.py` |
| `Forbidden / No access` | Account not in channel | Join the channel first |
| Empty / blank delivery | Old pyrogram in venv | Re-deploy — script reinstalls pyrofork into venv |
| `Peer id invalid: -100…` | Old pyrofork without patch | Update via `python deploy.py "..."` |
| `Unsupported start tag "emoji"` | Old code | Update — sanitizer auto-strips them |
| Bot silent | Service down | `journalctl -u tgbot -f` to see why |

---

## 📦 Dependencies

| Package | Version | Why |
|---------|---------|-----|
| `aiogram` | 3.7.0 | Modern async Bot API framework |
| **`pyrofork`** | **2.3.69** | MTProto user client (Layer 220, premium emojis, 2025 IDs) |
| `tgcrypto` | latest | Native crypto for blazing-fast pyrofork |
| `pymediainfo-pyrofork` | 6.0.2 | Video / audio metadata extraction |
| `aiohttp` | latest | Async HTTP + keep-alive server |
| `python-dotenv` | latest | `.env` loader |
| `requests` | latest | Sync HTTP utility |

---

## 🔒 Security

- ✅ **Zero hardcoded secrets** — everything via `.env`
- ✅ **`.env` and all session files** in `.gitignore`
- ✅ **Owner-only by default** — sudo is opt-in, per-user
- ✅ **Private channels** accessed through _your_ user account, not a shared one
- ✅ **No telemetry, no analytics, no phone-home** — your data is _yours_

---

<div align="center">

<br/>

### Built with obsession.

*Every bug in this README was a real production fire.*
*Every feature is the answer to one of them.*

<br/>

**If this bot saved you time — leave a ⭐ on GitHub.**
**If it didn't — open an issue and tell me why.**

<br/>

`Made with ❤️ + Python + Aiogram + Pyrofork`

</div>
