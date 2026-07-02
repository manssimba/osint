"""One-time interactive Telegram login for the telegram_mtproto source.

Usage (with TELEGRAM_API_ID / TELEGRAM_API_HASH set in .env):

    docker compose run --rm worker python -m app.telegram_login

Prompts for your phone number and login code, then persists a session file in
the telegram-sessions volume so the worker can read channels non-interactively.
"""
import asyncio

from telethon import TelegramClient

from app.config import get_settings


async def main() -> None:
    settings = get_settings()
    if not settings.telegram_enabled:
        print("Set TELEGRAM_API_ID and TELEGRAM_API_HASH first (see .env.example).")
        return
    client = TelegramClient(
        settings.telegram_session_path,
        int(settings.telegram_api_id),
        settings.telegram_api_hash,
    )
    await client.start()
    me = await client.get_me()
    print(f"Logged in as {me.username or me.first_name}. Session saved to "
          f"{settings.telegram_session_path}.session")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
