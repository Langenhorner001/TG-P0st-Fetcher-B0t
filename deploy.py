#!/usr/bin/env python3
"""
Deploy TG-POST-FETCHER-BOT to its production server.

Usage:
    python3 deploy.py "commit message"
    python3 deploy.py            # default: "updated"

Env (Replit Secrets, or this folder's .env, or root ../.env):
    EC2_HOST                (default: 138.128.243.189)
    EC2_USER                (default: root)
    EC2_SSH_PASSWORD        (required for password auth)
    FETCHER_DEPLOY_PATH     (default: /root/TG-POST-FETCHER-BOT)
    FETCHER_SERVICE         (default: tgbot)
"""

import datetime
import os
import sys
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Files/dirs we never want to overwrite on the server
EXCLUDES = [
    "venv", "__pycache__", ".git", "node_modules",
    "*.pyc", "*.pyo", "*.db", "*.sqlite", "*.sqlite3",
    ".env",                     # server ka apna .env hai — overwrite nahi karna
    "*.session", "*.session-journal",
    "owner_session.txt",        # session file overwrite mat karo
    "sudo_users.txt",           # runtime list overwrite mat karo
    "fetcher_stats.json",       # persistent stats overwrite mat karo
    "attached_assets",
    ".local", ".pythonlibs", ".cache", ".upm",
    "*.log",
]

# Colors
G = "\033[92m"; R = "\033[91m"; Y = "\033[93m"; C = "\033[96m"; B = "\033[1m"; X = "\033[0m"


def log(msg, color=""):
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"{color}[{ts}] {msg}{X}")


def header(t):
    print(f"\n{C}{'━'*55}{X}\n  {B}{t}{X}\n{C}{'━'*55}{X}")


def load_env():
    for env_file in (HERE / ".env", HERE.parent / ".env"):
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def ssh_base(password: str, user: str, host: str):
    common = [
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", "ConnectTimeout=20",
    ]
    if password:
        return [
            "sshpass", "-p", password, "ssh",
            "-o", "PubkeyAuthentication=no",
            "-o", "PreferredAuthentications=password",
            *common, f"{user}@{host}",
        ]
    return ["ssh", *common, f"{user}@{host}"]


def main():
    msg = sys.argv[1] if len(sys.argv) > 1 else "updated"

    load_env()
    host    = os.environ.get("EC2_HOST", "138.128.243.189")
    user    = os.environ.get("EC2_USER", "root")
    path    = os.environ.get("FETCHER_DEPLOY_PATH", "/root/TG-POST-FETCHER-BOT")
    service = os.environ.get("FETCHER_SERVICE", "tgbot")
    pwd     = os.environ.get("EC2_SSH_PASSWORD", "").strip()

    header(f"🛰  TG-POST-FETCHER  →  {user}@{host}")
    log(f"Source : {HERE}", C)
    log(f"Target : {path}", C)
    log(f"Service: {service}", C)
    log(f"Msg    : {msg}", C)

    if not pwd:
        log("EC2_SSH_PASSWORD not set in environment. Aborting.", R)
        sys.exit(1)

    tar_excludes = []
    for pat in EXCLUDES:
        tar_excludes += ["--exclude", pat]

    log("Packing files ...", C)
    tar_proc = subprocess.Popen(
        ["tar", "czf", "-", *tar_excludes, "-C", str(HERE), "."],
        stdout=subprocess.PIPE,
    )
    remote_cmd = (
        f"mkdir -p {path} && "
        f"tar xzf - -C {path} && "
        f"echo '--- synced ---' && "
        f"ls {path} | head -20"
    )
    log("Streaming to server ...", C)
    ssh = subprocess.Popen(
        ssh_base(pwd, user, host) + [remote_cmd], stdin=tar_proc.stdout
    )
    tar_proc.stdout.close()
    ssh_rc = ssh.wait()
    tar_rc = tar_proc.wait()

    if tar_rc != 0 or ssh_rc != 0:
        log(f"File sync failed (tar={tar_rc}, ssh={ssh_rc})", R)
        sys.exit(1)
    log("Files synced ✅", G)

    # ── Install / upgrade Python dependencies (into the SERVICE venv!) ─────
    # Service runs as `/root/TG-POST-FETCHER-BOT/venv/bin/python main.py`, so
    # deps MUST go into that venv — not system Python.
    # `pyrogram` and `pyrofork` share import namespace; force-uninstall first.
    log("Installing Python deps into venv (pyrofork etc.) ...", C)
    venv_pip = f"{path}/venv/bin/pip"
    pip_cmd = (
        f"cd {path} && "
        f"if [ ! -x {venv_pip} ]; then "
        f"  echo 'venv missing — creating'; "
        f"  python3 -m venv venv; "
        f"fi && "
        f"({venv_pip} uninstall -y pyrogram 2>/dev/null || true) && "
        f"{venv_pip} install --upgrade --no-cache-dir -r requirements.txt && "
        f"echo '--- installed pyro pkgs ---' && "
        f"{venv_pip} list 2>/dev/null | grep -iE 'pyro|tgcrypto'"
    )
    rp = subprocess.run(ssh_base(pwd, user, host) + [pip_cmd])
    if rp.returncode != 0:
        log("pip install failed — service NOT restarted.", R)
        sys.exit(1)
    log("Dependencies updated ✅", G)

    log(f"Restarting service: {service} ...", C)
    r = subprocess.run(
        ssh_base(pwd, user, host) + [
            f"sudo systemctl restart {service} && "
            f"sleep 2 && "
            f"systemctl is-active {service} && "
            f"systemctl status {service} --no-pager -n 5"
        ],
    )
    if r.returncode != 0:
        log("Service restart failed (check server logs).", R)
        sys.exit(1)
    log("Service restarted ✅", G)

    print(f"\n{C}{'━'*55}{X}\n  {G}📊  SUMMARY{X}\n{C}{'━'*55}{X}")
    print(f"  Server  : ✅\n  Service : ✅ {service} active\n")


if __name__ == "__main__":
    main()
