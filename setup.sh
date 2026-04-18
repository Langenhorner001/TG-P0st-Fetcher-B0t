#!/bin/bash

# ─────────────────────────────────────────────
#   TG Post Fetcher Bot — AWS EC2 Setup Script
# ─────────────────────────────────────────────

set -e

# ── Colors ────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

ok()   { echo -e "  ${GREEN}✅ $1${NC}"; }
warn() { echo -e "  ${YELLOW}⚠️  $1${NC}"; }
err()  { echo -e "  ${RED}❌ $1${NC}"; exit 1; }
info() { echo -e "  ${CYAN}ℹ  $1${NC}"; }

# ── Helper: read value with visible input ─────
# Usage: ask_input "VAR_NAME" "Prompt label" required|optional
ask_input() {
    local __var=$1
    local label=$2
    local required=${3:-required}
    local val=""

    while true; do
        echo -ne "  ${BOLD}→ Paste karo aur Enter dabao:${NC} "
        read -r val
        val=$(echo "$val" | xargs)   # trim whitespace

        if [ -z "$val" ]; then
            if [ "$required" = "optional" ]; then
                warn "$label blank rakha — baad mein add kar lena."
                break
            else
                echo -e "  ${RED}  Yeh field khali nahi chhod sakte! Dobara try karo.${NC}"
            fi
        else
            ok "$label set ho gaya!"
            break
        fi
    done

    printf -v "$__var" '%s' "$val"
}

# ── Banner ────────────────────────────────────
clear
echo ""
echo -e "${CYAN}${BOLD}╔══════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}${BOLD}║      ⚡  TG POST FETCHER BOT SETUP  ⚡      ║${NC}"
echo -e "${CYAN}${BOLD}║         AWS EC2 One-Click Deployer          ║${NC}"
echo -e "${CYAN}${BOLD}╚══════════════════════════════════════════════╝${NC}"
echo ""

# ── 1. System Update ──────────────────────────
echo -e "${BOLD}━━━━━━ 📦 [1/5] System Update ━━━━━━${NC}"
sudo apt-get update -y -q
sudo apt-get upgrade -y -q
sudo apt-get install -y -q python3 python3-pip python3-venv git screen curl
ok "System updated & ready!"
echo ""

# ── 2. Virtual Environment ────────────────────
echo -e "${BOLD}━━━━━━ 🐍 [2/5] Python Environment ━━━━━━${NC}"
if [ -d "venv" ]; then
    warn "venv pehle se maujood hai — skip kar raha hoon."
else
    python3 -m venv venv
fi
source venv/bin/activate
ok "Virtual environment ready!"
echo ""

# ── 3. Dependencies ───────────────────────────
echo -e "${BOLD}━━━━━━ 📥 [3/5] Dependencies Install ━━━━━━${NC}"
pip install --upgrade pip -q
pip install -q \
    aiogram==3.7.0 \
    aiohttp \
    pyrogram==2.0.106 \
    tgcrypto \
    python-dotenv \
    requests
ok "Sab dependencies install ho gayi!"
echo ""

# ── 4. Secrets Setup ──────────────────────────
echo -e "${BOLD}━━━━━━ 🔐 [4/5] Bot Secrets Setup ━━━━━━${NC}"
echo ""
echo -e "  ${YELLOW}NOTE: Sabka input VISIBLE hai — seedha paste karo.${NC}"
echo -e "  ${YELLOW}Koi bhi value wrong lage toh Ctrl+C dabao aur dobara chalao.${NC}"
echo ""

# ── BOT_TOKEN ─────────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  1/6  BOT_TOKEN                             │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kahan se milega:                           │"
echo    "  │  → Telegram mein @BotFather open karo       │"
echo    "  │  → /mybots → apna bot → API Token copy karo │"
echo    "  │  Format: 123456789:AAFxxxxxxxxxxxxxxxxxxxxxx │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
ask_input BOT_TOKEN "BOT_TOKEN"

# Validate format
if [[ ! "$BOT_TOKEN" =~ ^[0-9]+:[A-Za-z0-9_-]{35,}$ ]]; then
    warn "Token format sahi nahi lagta — phir bhi continue kar raha hoon."
    info "Sahi format: 123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
fi
echo ""

# ── OWNER_ID ──────────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  2/6  OWNER_ID                              │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kahan se milega:                           │"
echo    "  │  → Telegram mein @userinfobot ko msg karo   │"
echo    "  │  → Ya @getmyid_bot use karo                 │"
echo    "  │  Format: sirf numbers, jaise 123456789      │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
ask_input OWNER_ID "OWNER_ID"

if [[ ! "$OWNER_ID" =~ ^[0-9]+$ ]]; then
    warn "OWNER_ID sirf numbers hone chahiye — check karo."
fi
echo ""

# ── TELEGRAM_API ──────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  3/6  TELEGRAM_API (API ID)                 │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kahan se milega:                           │"
echo    "  │  → Browser mein: https://my.telegram.org    │"
echo    "  │  → Phone number se login karo               │"
echo    "  │  → API development tools → App banao        │"
echo    "  │  → API ID (number) milega                   │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
ask_input TELEGRAM_API "TELEGRAM_API"

if [[ ! "$TELEGRAM_API" =~ ^[0-9]+$ ]]; then
    warn "API ID sirf numbers hone chahiye — check karo."
fi
echo ""

# ── TELEGRAM_HASH ─────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  4/6  TELEGRAM_HASH (API Hash)              │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kahan se milega:                           │"
echo    "  │  → Same page: my.telegram.org               │"
echo    "  │  → API Hash field (32 char hex string)      │"
echo    "  │  → Jaise: a1b2c3d4e5f6...                   │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
ask_input TELEGRAM_HASH "TELEGRAM_HASH"

if [[ ${#TELEGRAM_HASH} -lt 30 ]]; then
    warn "TELEGRAM_HASH chhota lag raha hai — 32 chars ka hona chahiye."
fi
echo ""

# ── SESSION_STRING ────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  5/6  SESSION_STRING (Optional)             │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kahan se milega:                           │"
echo    "  │  → get_session.py apne PC pe chalao         │"
echo    "  │  → Ya bot start hone ke baad /login karo    │"
echo    "  │  Blank chhod sakte ho — Enter dabao         │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
echo -ne "  ${BOLD}→ SESSION_STRING (blank ke liye sirf Enter):${NC} "
read -r SESSION_STRING
SESSION_STRING=$(echo "$SESSION_STRING" | xargs)
if [ -z "$SESSION_STRING" ]; then
    warn "SESSION_STRING nahi diya — baad mein /login se kar lena."
else
    ok "SESSION_STRING set ho gaya!"
fi
echo ""

# ── BASE_URL ──────────────────────────────────
echo -e "${BOLD}  ┌─────────────────────────────────────────────┐${NC}"
echo -e "${BOLD}  │  6/6  BASE_URL (Optional — Keep Alive)      │${NC}"
echo -e "${BOLD}  ├─────────────────────────────────────────────┤${NC}"
echo    "  │  Kya hai: Server ka public IP/URL           │"
echo    "  │  → AWS Console → EC2 → Public IPv4          │"
echo    "  │  Format: http://YOUR_EC2_IP                 │"
echo    "  │  Blank chhod sakte ho — Enter dabao         │"
echo -e "${BOLD}  └─────────────────────────────────────────────┘${NC}"
echo -ne "  ${BOLD}→ BASE_URL (blank ke liye sirf Enter):${NC} "
read -r BASE_URL
BASE_URL=$(echo "$BASE_URL" | xargs)
if [ -z "$BASE_URL" ]; then
    warn "BASE_URL nahi diya — keep-alive ping off rahega."
else
    ok "BASE_URL set ho gaya!"
fi
echo ""

# ── Confirm before writing ────────────────────
echo -e "${BOLD}━━━━━━ 📋 Confirm Karo ━━━━━━${NC}"
echo ""
echo -e "  ${CYAN}Yeh values .env mein save hongi:${NC}"
echo ""
echo    "  BOT_TOKEN    = ${BOT_TOKEN:0:20}..."
echo    "  OWNER_ID     = ${OWNER_ID}"
echo    "  TELEGRAM_API = ${TELEGRAM_API}"
echo    "  TELEGRAM_HASH= ${TELEGRAM_HASH:0:8}..."
echo    "  SESSION_STRING= ${SESSION_STRING:0:15}..."
echo    "  BASE_URL     = ${BASE_URL:-'(blank)'}"
echo ""
echo -ne "  ${BOLD}Sab theek hai? (y/n): ${NC}"
read -r confirm
if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
    echo ""
    warn "Setup cancel kar diya. Script dobara chalao: ./setup.sh"
    exit 0
fi
echo ""

# ── Write .env ────────────────────────────────
cat > .env <<EOF
BOT_TOKEN=${BOT_TOKEN}
OWNER_ID=${OWNER_ID}
TELEGRAM_API=${TELEGRAM_API}
TELEGRAM_HASH=${TELEGRAM_HASH}
SESSION_STRING=${SESSION_STRING}
BASE_URL=${BASE_URL}
EOF

ok ".env file ban gayi!"
chmod 600 .env
ok ".env permissions secure kar di (600)!"
echo ""

# ── 5. Systemd Service ────────────────────────
echo -e "${BOLD}━━━━━━ ⚙️  [5/5] Systemd Service Setup ━━━━━━${NC}"

WORK_DIR=$(pwd)
PYTHON_PATH="${WORK_DIR}/venv/bin/python"
USER_NAME=$(whoami)

sudo tee /etc/systemd/system/tgbot.service > /dev/null <<EOF
[Unit]
Description=TG Post Fetcher Bot
After=network.target
StartLimitIntervalSec=60
StartLimitBurst=5

[Service]
Type=simple
User=${USER_NAME}
WorkingDirectory=${WORK_DIR}
ExecStart=${PYTHON_PATH} main.py
Restart=always
RestartSec=5
EnvironmentFile=${WORK_DIR}/.env
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable tgbot
sudo systemctl start tgbot

sleep 2

# Check if started successfully
if sudo systemctl is-active --quiet tgbot; then
    ok "Bot service chal raha hai!"
else
    warn "Service start mein masla — logs check karo:"
    info "sudo journalctl -u tgbot -n 30 --no-pager"
fi

# ── Done ──────────────────────────────────────
echo ""
echo -e "${GREEN}${BOLD}╔══════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}${BOLD}║    🎉  BOT SUCCESSFULLY DEPLOY HO GAYA!     ║${NC}"
echo -e "${GREEN}${BOLD}╚══════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BOLD}  📋 Useful Commands:${NC}"
echo ""
echo    "  📊 Status:      sudo systemctl status tgbot"
echo    "  📜 Live Logs:   sudo journalctl -u tgbot -f"
echo    "  🔄 Restart:     sudo systemctl restart tgbot"
echo    "  🛑 Stop:        sudo systemctl stop tgbot"
echo    "  ✏️  .env edit:   nano .env && sudo systemctl restart tgbot"
echo ""

if [ -z "$SESSION_STRING" ]; then
    echo -e "  ${YELLOW}⚠️  SESSION_STRING nahi diya tha.${NC}"
    echo    "  Bot Telegram pe /login command do aur"
    echo    "  apna account connect karo!"
    echo ""
fi

echo -e "  ${CYAN}Bot 24/7 online rahega — crash par khud restart hoga! 🚀${NC}"
echo ""
