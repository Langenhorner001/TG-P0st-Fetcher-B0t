import asyncio
from pyrogram import Client

API_ID = input("API ID daalo (my.telegram.org se): ").strip()
API_HASH = input("API Hash daalo (my.telegram.org se): ").strip()

async def main():
    async with Client("my_session", api_id=int(API_ID), api_hash=API_HASH, in_memory=True) as app:
        session = await app.export_session_string()
        print("\n" + "="*60)
        print("TUMHARI SESSION STRING (yeh copy karo):")
        print("="*60)
        print(session)
        print("="*60)
        print("\nYeh string Replit Secrets mein SESSION_STRING naam se add karo.")

asyncio.run(main())
