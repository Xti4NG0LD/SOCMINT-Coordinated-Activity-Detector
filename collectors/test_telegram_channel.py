
import os
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from telethon import TelegramClient

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

API_ID = int(os.getenv("TELEGRAM_API_ID"))
API_HASH = os.getenv("TELEGRAM_API_HASH")

async def main():

    client = TelegramClient(
        str(BASE_DIR / "socmint_session"),
        API_ID,
        API_HASH
    )

    await client.start()

    channel_name = "CyberSecurity_Guard"

    try:
        print(f"\nChecking channel: @{channel_name}")

        entity = await client.get_entity(channel_name)

        print(f"Channel title: {entity.title}")
        print(f"Channel ID: {entity.id}")

        print("\nFetching latest 20 messages...\n")

        count = 0

        async for message in client.iter_messages(
            entity,
            limit=20
        ):
            if not message.message:
                continue

            count += 1

            print("-" * 50)
            print(f"Message ID: {message.id}")
            print(f"Date: {message.date}")
            print(f"Text: {message.message[:250]}")

        print("\nTotal messages retrieved:", count)

    except Exception as error:
        print("ERROR:", error)

    finally:
        await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
