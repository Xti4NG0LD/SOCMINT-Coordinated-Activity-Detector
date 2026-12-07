
import json
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def parse_timestamp(value):
    """Convert timestamps into a consistent UTC format."""

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc).isoformat()

    except (ValueError, TypeError):
        return None


def safe_int(value):
    """Convert values to integers safely."""

    try:
        return int(value or 0)
    except (ValueError, TypeError):
        return 0


def normalize_reactions(reactions):
    """Convert Telegram reactions into a total count."""

    if not isinstance(reactions, list):
        return 0

    return sum(
        safe_int(item.get("count", 0))
        for item in reactions
        if isinstance(item, dict)
    )


def read_json(file_path):
    """Read a JSON file safely."""

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)

    except (OSError, json.JSONDecodeError) as error:
        print(f"[ERROR] Cannot read {file_path.name}: {error}")
        return None


# ==================================================
# 3. TELEGRAM NORMALIZER
# ==================================================

def normalize_telegram(post, source_file):

    message_id = post.get("message_id")

    if message_id is None:
        return None

    reactions = normalize_reactions(
        post.get("reactions", [])
    )

    return {
        "platform": "telegram",

        "content_id": str(message_id),

        "author": post.get("channel_username")
                  or post.get("channel"),

        "author_id": post.get("sender_id"),

        "channel": post.get("channel"),

        "title": None,

        "text": post.get("text", ""),

        "description": None,

        "published_at": parse_timestamp(
            post.get("published_at")
        ),

        "engagement": {
            "views": safe_int(post.get("views")),
            "likes": None,
            "comments": safe_int(post.get("replies")),
            "shares": safe_int(post.get("forwards")),
            "reactions": reactions
        },

        "media": {
            "type": post.get("media_type"),
            "has_media": bool(post.get("has_media", False))
        },

        "tags": [],

        "matched_keywords": post.get(
            "matched_keywords", []
        ),

        "url": post.get("link"),

        "comments_data": [],

        "source_file": source_file
    }


# ==================================================
# 4. YOUTUBE NORMALIZER
# ==================================================

def normalize_youtube(video, source_file):

    video_id = video.get("video_id")

    if not video_id:
        return None

    title = video.get("title", "")
    description = video.get("description", "")

    combined_text = "\n".join(
        value for value in [title, description] if value
    )

    comments = video.get("comments", [])

    return {
        "platform": "youtube",

        "content_id": str(video_id),

        "author": video.get("channel"),

        "author_id": video.get("channel_id"),

        "channel": video.get("channel"),

        "title": title,

        "text": combined_text,

        "description": description,

        "published_at": parse_timestamp(
            video.get("published_at")
        ),

        "engagement": {
            "views": safe_int(video.get("views")),
            "likes": safe_int(video.get("likes")),
            "comments": safe_int(video.get("comments_count")),
            "shares": None,
            "reactions": None
        },

        "media": {
            "type": "video",
            "has_media": True,
            "duration": video.get("duration")
        },

        "tags": video.get("tags", []),

        "matched_keywords": [],

        "url": video.get("link"),

        "comments_data": comments,

        "comment_status": video.get("comment_status"),

        "source_file": source_file
    }


# ==================================================
# 5. PLATFORM DETECTION
# ==================================================

def normalize_record(platform, record, source_file):

    if platform == "telegram":
        return normalize_telegram(record, source_file)

    if platform == "youtube":
        return normalize_youtube(record, source_file)

    return None


# ==================================================
# 6. LOAD AND PROCESS RAW DATA
# ==================================================

def load_and_normalize(input_files=None):

    normalized_posts = []
    errors = []

    if input_files is None:
        files = sorted(RAW_DIR.glob("*.json"))
    else:
        files = [Path(file_path) for file_path in input_files]

    print("\n" + "=" * 60)
    print("SOCMINT - UNIFIED DATA PROCESSOR")
    print("=" * 60)

    print(f"\nRaw JSON files discovered: {len(files)}")

    if not files:
        print("[WARNING] No JSON files found in data/raw/")
        return [], errors

    for file_path in files:

        print(f"\nProcessing: {file_path.name}")

        data = read_json(file_path)

        if not isinstance(data, dict):
            errors.append({
                "file": file_path.name,
                "error": "Invalid JSON structure"
            })
            continue

        platform = str(
            data.get("platform", "")
        ).lower()

        if platform not in ["telegram", "youtube"]:
            errors.append({
                "file": file_path.name,
                "error": f"Unsupported platform: {platform}"
            })
            print("[SKIPPED] Unsupported platform")
            continue

        # Telegram uses posts; YouTube uses videos.
        records_key = (
            "posts" if platform == "telegram"
            else "videos"
        )

        records = data.get(records_key, [])

        if not isinstance(records, list):
            errors.append({
                "file": file_path.name,
                "error": "Invalid records list"
            })
            continue

        processed_count = 0

        for record in records:

            if not isinstance(record, dict):
                continue

            normalized = normalize_record(
                platform,
                record,
                file_path.name
            )

            if normalized:
                normalized_posts.append(normalized)
                processed_count += 1
            else:
                errors.append({
                    "file": file_path.name,
                    "error": "Record missing required content ID"
                })

        print(
            f"[SUCCESS] Normalized {processed_count} "
            f"{platform} records"
        )

    return normalized_posts, errors


# ==================================================
# 7. REMOVE DUPLICATES
# ==================================================

def remove_duplicates(posts):

    unique_posts = []
    seen = set()
    duplicate_count = 0

    for post in posts:

        unique_key = (
            post["platform"],
            post["content_id"]
        )

        if unique_key in seen:
            duplicate_count += 1
            continue

        seen.add(unique_key)
        unique_posts.append(post)

    return unique_posts, duplicate_count


# ==================================================
# 8. GENERATE STATISTICS
# ==================================================

def generate_statistics(posts):

    platform_counts = Counter(
        post["platform"] for post in posts
    )

    missing_dates = sum(
        1 for post in posts
        if not post.get("published_at")
    )

    missing_text = sum(
        1 for post in posts
        if not post.get("text")
    )

    return {
        "total_posts": len(posts),

        "platform_breakdown": dict(platform_counts),

        "missing_dates": missing_dates,

        "missing_text": missing_text,

        "normalization_timestamp": datetime.now(
            timezone.utc
        ).isoformat()
    }


# ==================================================
# 9. EXPORT PROCESSED DATA
# ==================================================

def export_data(
    posts,
    errors,
    duplicate_count,
    output_dir=None,
    filename_prefix="unified_dataset"
):

    statistics = generate_statistics(posts)

    results = {
        "project": "SOCMINT Coordinated Activity Detector",

        "dataset": "Unified SOCMINT Dataset",

        "statistics": statistics,

        "duplicate_records_removed": duplicate_count,

        "processing_errors": errors,

        "posts": posts
    }

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    if output_dir is None:
        output_dir = PROCESSED_DIR

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = (
        output_dir /
        f"{filename_prefix}_{timestamp}.json"
    )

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

    return output_path, statistics


# ==================================================
# 10. MAIN
# ==================================================

def main(input_files=None, output_dir=None):

    posts, errors = load_and_normalize(input_files)

    if not posts:
        print("\nNo records available for processing.")
        print(f"Errors: {len(errors)}")
        return

    unique_posts, duplicate_count = remove_duplicates(
        posts
    )

    output_path, statistics = export_data(
        unique_posts,
        errors,
        duplicate_count,
        output_dir=output_dir
    )

    print("\n" + "=" * 60)
    print("DATA NORMALIZATION COMPLETED")
    print("=" * 60)

    print(
        f"Total normalized posts: "
        f"{statistics['total_posts']}"
    )

    print(
        f"Telegram posts: "
        f"{statistics['platform_breakdown'].get('telegram', 0)}"
    )

    print(
        f"YouTube posts: "
        f"{statistics['platform_breakdown'].get('youtube', 0)}"
    )

    print(f"Duplicates removed: {duplicate_count}")

    print(
        f"Missing publication dates: "
        f"{statistics['missing_dates']}"
    )

    print(f"Processing errors: {len(errors)}")

    print(f"\nOutput: {output_path}")

    return output_path, statistics


if __name__ == "__main__":
    main()
