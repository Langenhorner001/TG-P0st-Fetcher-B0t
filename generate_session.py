"""
Run this on YOUR LOCAL COMPUTER to generate a session string for the bot.

Requirements:
    pip install pyrogram tgcrypto

Then run:
    python generate_session.py
"""

import asyncio
import sys

# Fix for Python 3.12+ event loop issue with Pyrogram
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

from pyrogram import Client  # noqa: E402


async def main():
    print("=== Pyrogram Session Generator ===\n")
    api_id = int(input("Enter your API ID (from my.telegram.org): ").strip())
    api_hash = input("Enter your API Hash: ").strip()

    print("\nStarting Telegram login...")
    async with Client(
        name="session_gen",
        api_id=api_id,
        api_hash=api_hash,
        in_memory=True,
    ) as app:
        session_string = await app.export_session_string()
        print("\n" + "=" * 60)
        print("SESSION STRING — copy everything between the lines:")
        print("=" * 60)
        print(session_string)
        print("=" * 60)
        print("\nPaste this as SESSION_STRING in Replit Secrets. Done!")


loop.run_until_complete(main())
