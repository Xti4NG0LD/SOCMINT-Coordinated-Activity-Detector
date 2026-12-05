
import os
import asyncio
from dotenv import load_dotenv
from telethon import TelegramClient

# Load environment variables
load_dotenv()

API_ID = int(os.getenv("TELEGRAM_API_ID"))
API_HASH = os.getenv("TELEGRAM_API_HASH")

SESSION_NAME = "socmint_session"


async def test_telegram_connection():
    client = TelegramClient(
        SESSION_NAME,
        API_ID,
        API_HASH
    )

    try:
        print("Connecting to Telegram...")

        await client.start()

        me = await client.get_me()

        print("\nSuccessfully connected to Telegram!")
        print(f"Account ID: {me.id}")
        print(f"Username: @{me.username}" if me.username else "No username set")

    except Exception as e:
        print(f"Connection failed: {e}")

    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(test_telegram_connection())
