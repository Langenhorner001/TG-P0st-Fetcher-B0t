#!/usr/bin/env python3
"""
Force-push tg-post-fetcher folder to its OWN GitHub repo.

Usage:
    python3 push.py "commit message"
    python3 push.py            # default: "updated"

Requires GITHUB_TOKEN in env (or in local .env or root ../.env).
Repo URL can be overridden via env var FETCHER_REPO_URL.
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

DEFAULT_REPO = "https://github.com/Langenhorner001/TG-P0st-Fetcher-B0t.git"
BRANCH = "main"
HERE = Path(__file__).resolve().parent


def load_env():
    # Load this folder's .env first, then fall back to root project .env
    for env_file in (HERE / ".env", HERE.parent / ".env"):
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def run(cmd, check=True):
    print(f"\n$ {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    r = subprocess.run(cmd, cwd=HERE, shell=isinstance(cmd, str))
    if check and r.returncode != 0:
        print(f"\n[push.py] Command failed (exit {r.returncode}). Aborting.")
        sys.exit(r.returncode)
    return r.returncode


def main():
    msg = sys.argv[1] if len(sys.argv) > 1 else "updated"

    load_env()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("[push.py] ERROR: GITHUB_TOKEN not set.")
        print("  Add it to .env  ->  GITHUB_TOKEN=ghp_xxxxxxxxxxxx")
        sys.exit(1)

    repo_url = os.environ.get("FETCHER_REPO_URL", DEFAULT_REPO).strip()
    remote = repo_url.replace("https://", f"https://{token}@", 1)

    # 1) wipe local .git so we always start clean
    git_dir = HERE / ".git"
    if git_dir.exists():
        print(f"[push.py] Removing existing .git in {HERE}")
        shutil.rmtree(git_dir)

    # 2) re-init + commit + force-push
    run(["git", "init"])
    run(["git", "add", "."])
    run(["git", "-c", "user.email=push@local", "-c", "user.name=push.py",
         "commit", "--allow-empty", "-m", msg])
    run(["git", "branch", "-M", BRANCH])
    run(["git", "remote", "add", "origin", remote])
    run(["git", "push", "-u", "origin", BRANCH, "--force"])

    print(f"\n[push.py] Done. Pushed '{msg}' to {repo_url} ({BRANCH}).")


if __name__ == "__main__":
    main()
