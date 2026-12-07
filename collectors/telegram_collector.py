
import os
import re
import json
import asyncio

from pathlib import Path
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import FloodWaitError


# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "data" / "raw"
SESSION_PATH = BASE_DIR / "socmint_session"

load_dotenv(BASE_DIR / ".env")

API_ID = os.getenv("TELEGRAM_API_ID")
API_HASH = os.getenv("TELEGRAM_API_HASH")

if not API_ID or not API_HASH:
    raise RuntimeError(
        "Telegram API credentials are missing. "
        "Check your .env file."
    )

API_ID = int(API_ID)


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def parse_date(value):
    """Convert a YYYY-MM-DD string into UTC datetime."""

    try:
        return datetime.strptime(
            value.strip(), "%Y-%m-%d"
        ).replace(tzinfo=timezone.utc)

    except ValueError:
        raise ValueError(
            f"Invalid date: {value}. Use YYYY-MM-DD."
        )


def safe_filename(value):
    """Create a safe filename."""

    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", value)

    return value[:60] or "telegram"


def parse_keywords(value):
    """Convert comma-separated keywords into a list."""

    keywords = [
        item.strip()
        for item in value.split(",")
        if item.strip()
    ]

    # Remove duplicate keywords, ignoring case.
    unique = {}

    for keyword in keywords:
        unique.setdefault(keyword.casefold(), keyword)

    return list(unique.values())


def find_matching_keywords(text, keywords):
    """
    Find all keywords appearing in a message.
    Matching is case-insensitive and uses substring matching.
    """

    if not text:
        return []

    normalized_text = text.casefold()

    return [
        keyword
        for keyword in keywords
        if keyword.casefold() in normalized_text
    ]


def get_reactions(message):
    """Extract available reaction counts."""

    output = []

    if not message.reactions:
        return output

    for reaction in message.reactions.results:

        reaction_type = reaction.reaction

        emoji = getattr(
            reaction_type,
            "emoticon",
            None
        )

        if not emoji:
            emoji = getattr(
                reaction_type,
                "document_id",
                None
            )

        output.append({
            "reaction": str(emoji),
            "count": reaction.count
        })

    return output


def get_media_type(message):
    """Identify attached media."""

    if not message.media:
        return None

    return type(message.media).__name__


def get_post_link(username, message_id):
    """Generate a public Telegram message link."""

    return f"https://t.me/{username}/{message_id}"


# ==================================================
# 3. TELEGRAM COLLECTION ENGINE
# ==================================================

async def collect_channel(
    client,
    channel_username,
    keywords,
    start_date,
    end_date,
    max_messages
):

    print(f"\nCollecting from: @{channel_username}")

    posts = []
    scanned = 0

    try:

        entity = await client.get_entity(
            channel_username
        )

        username = getattr(
            entity,
            "username",
            None
        )

        if not username:
            print("Skipped: channel has no public username.")
            return posts, scanned

        channel_title = getattr(
            entity,
            "title",
            username
        )

        print(f"Channel title: {channel_title}")

        # Retrieve messages locally instead of using
        # Telegram's server-side keyword search.

        async for message in client.iter_messages(
            entity,
            limit=max_messages,
            wait_time=1
        ):

            if not message.date:
                continue

            message_date = message.date

            if message_date.tzinfo is None:
                message_date = message_date.replace(
                    tzinfo=timezone.utc
                )

            # Messages are retrieved newest first.
            # Stop once messages are older than our range.

            if message_date < start_date:
                break

            if message_date >= end_date:
                continue

            scanned += 1

            message_text = message.message or ""

            matched_keywords = find_matching_keywords(
                message_text,
                keywords
            )

            # Skip messages without matching keywords.
            if not matched_keywords:
                continue

            post = {
                "platform": "telegram",

                "channel": channel_title,
                "channel_username": username,
                "channel_id": entity.id,

                "message_id": message.id,
                "sender_id": message.sender_id,

                "text": message_text,

                "published_at": message_date.isoformat(),

                "matched_keywords": matched_keywords,

                "views": message.views,
                "forwards": message.forwards,

                "replies": (
                    message.replies.replies
                    if message.replies else 0
                ),

                "reactions": get_reactions(message),

                "media_type": get_media_type(message),
                "has_media": message.media is not None,

                "link": get_post_link(
                    username,
                    message.id
                )
            }

            posts.append(post)

        print(f"Messages scanned: {scanned}")
        print(f"Matching posts: {len(posts)}")

    except FloodWaitError as error:

        print(
            f"Telegram rate limit encountered. "
            f"Wait {error.seconds} seconds before retrying."
        )

    except Exception as error:

        print(
            f"Collection error for "
            f"@{channel_username}: {error}"
        )

    return posts, scanned


# ==================================================
# 4. MAIN APPLICATION
# ==================================================

async def main(
    keyword_input=None,
    channels_input=None,
    start_input=None,
    end_input=None,
    limit_input=None,
    output_dir=None
):

    print("=" * 60)
    print("SOCMINT - ADVANCED TELEGRAM COLLECTOR")
    print("=" * 60)

    # Collect user inputs when running from the terminal.
    # Dashboard users can pass these values directly.

    if keyword_input is None:

        keyword_input = input(
            "\nEnter keywords (comma-separated): "
        ).strip()

        channels_input = input(
            "Enter public channel usernames "
            "(comma-separated, without @): "
        ).strip()

        start_input = input(
            "Start date (YYYY-MM-DD): "
        ).strip()

        end_input = input(
            "End date (YYYY-MM-DD): "
        ).strip()

        limit_input = input(
            "Maximum messages to scan per channel [5000]: "
        ).strip()

    keywords = parse_keywords(keyword_input)

    channels = [
        channel.strip().lstrip("@")
        for channel in channels_input.split(",")
        if channel.strip()
    ]

    channels = list(dict.fromkeys(channels))

    if not keywords or not channels:
        print("Keywords and channels are required.")
        return

    try:

        start_date = parse_date(start_input)
        end_date = parse_date(end_input)

        if end_date < start_date:
            raise ValueError(
                "End date cannot be earlier than start date."
            )

        # Make the end date inclusive.
        end_exclusive = end_date + timedelta(days=1)

        max_messages = (
            int(limit_input)
            if limit_input
            else 5000
        )

        if max_messages <= 0:
            raise ValueError(
                "Maximum messages must be greater than zero."
            )

    except ValueError as error:

        print(f"Input error: {error}")
        return

    print("\nCollection configuration:")
    print(f"Keywords: {keywords}")
    print(f"Channels: {channels}")
    print(f"Start: {start_date.isoformat()}")
    print(f"End: {end_exclusive.isoformat()}")
    print(f"Scan limit per channel: {max_messages}")

    client = TelegramClient(
        str(SESSION_PATH),
        API_ID,
        API_HASH
    )

    all_posts = []
    total_scanned = 0

    try:

        await client.start()

        print("\nTelegram authentication successful.")

        for channel in channels:

            posts, scanned = await collect_channel(
                client=client,
                channel_username=channel,
                keywords=keywords,
                start_date=start_date,
                end_date=end_exclusive,
                max_messages=max_messages
            )

            all_posts.extend(posts)
            total_scanned += scanned

    finally:

        await client.disconnect()

    # ==================================================
    # 5. EXPORT RESULTS
    # ==================================================

    run_output_dir = (
        Path(output_dir)
        if output_dir is not None
        else OUTPUT_DIR
    )

    run_output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    filename = (
        f"telegram_{safe_filename(keywords[0])}_"
        f"{timestamp}.json"
    )

    output_path = run_output_dir / filename

    results = {

        "topic": keyword_input,

        "platform": "telegram",

        "date_range": {
            "start": start_date.isoformat(),
            "end": end_date.isoformat()
        },

        "collection_configuration": {
            "keywords": keywords,
            "channels": channels,
            "max_messages_per_channel": max_messages
        },

        "statistics": {
            "total_channels": len(channels),
            "total_messages_scanned": total_scanned,
            "total_matching_posts": len(all_posts)
        },

        "posts": all_posts
    }

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4,
            ensure_ascii=False
        )

    # ==================================================
    # 6. COLLECTION SUMMARY
    # ==================================================

    print("\n" + "=" * 60)
    print("COLLECTION COMPLETED")
    print("=" * 60)

    print(f"Channels processed: {len(channels)}")
    print(f"Messages scanned: {total_scanned}")
    print(f"Matching posts: {len(all_posts)}")

    print(f"\nJSON output: {output_path}")

    return output_path, results

if __name__ == "__main__":

    asyncio.run(main())
