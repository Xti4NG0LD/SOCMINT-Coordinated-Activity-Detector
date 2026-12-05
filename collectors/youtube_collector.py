
import os
import re
import json
import time

from pathlib import Path
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "data" / "raw"

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("YOUTUBE_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "YouTube API key missing. Check your .env file."
    )

YOUTUBE_API_SERVICE = "youtube"
YOUTUBE_API_VERSION = "v3"


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def parse_date(value):
    """Convert YYYY-MM-DD into UTC datetime."""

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
    return value[:60] or "youtube"


def build_youtube_client():
    """Initialize YouTube Data API client."""

    return build(
        YOUTUBE_API_SERVICE,
        YOUTUBE_API_VERSION,
        developerKey=API_KEY,
        cache_discovery=False
    )


def get_video_ids(youtube, keyword, start_date,
                  end_exclusive, max_videos):

    """Search YouTube videos within a date range."""

    video_ids = []
    next_page_token = None

    while len(video_ids) < max_videos:

        remaining = max_videos - len(video_ids)

        response = youtube.search().list(
            part="snippet",
            q=keyword,
            type="video",
            order="date",
            publishedAfter=start_date.isoformat(),
            publishedBefore=end_exclusive.isoformat(),
            maxResults=min(50, remaining),
            pageToken=next_page_token
        ).execute()

        for item in response.get("items", []):

            video_id = item["id"].get("videoId")

            if video_id:
                video_ids.append(video_id)

        next_page_token = response.get("nextPageToken")

        if not next_page_token:
            break

    return list(dict.fromkeys(video_ids))


def get_video_details(youtube, video_ids):

    """Retrieve video metadata and engagement metrics."""

    videos = []

    for index in range(0, len(video_ids), 50):

        batch = video_ids[index:index + 50]

        response = youtube.videos().list(
            part="snippet,statistics,contentDetails",
            id=",".join(batch)
        ).execute()

        videos.extend(response.get("items", []))

    return videos


def collect_comments(youtube, video_id, max_comments=20):

    """
    Retrieve available top-level comments.
    Comments may be disabled or unavailable.
    """

    comments = []
    status = "available"

    try:

        response = youtube.commentThreads().list(
            part="snippet",
            videoId=video_id,
            maxResults=min(max_comments, 100),
            order="relevance",
            textFormat="plainText"
        ).execute()

        for item in response.get("items", []):

            top_comment = (
                item["snippet"]["topLevelComment"]["snippet"]
            )

            comments.append({
                "author": top_comment.get("authorDisplayName"),
                "text": top_comment.get("textDisplay"),
                "published_at": top_comment.get("publishedAt"),
                "like_count": top_comment.get("likeCount", 0),
                "reply_count": item["snippet"].get(
                    "totalReplyCount", 0
                )
            })

    except HttpError as error:

        status = "unavailable"

        print(
            f"Comments unavailable for video "
            f"{video_id}: {error}"
        )

    return comments, status


# ==================================================
# 3. VIDEO COLLECTION ENGINE
# ==================================================

def collect_videos(
    youtube,
    keyword,
    start_date,
    end_exclusive,
    max_videos,
    comments_per_video
):

    print(f"\nSearching YouTube for: {keyword}")

    video_ids = get_video_ids(
        youtube,
        keyword,
        start_date,
        end_exclusive,
        max_videos
    )

    print(f"Videos discovered: {len(video_ids)}")

    if not video_ids:
        return []

    video_details = get_video_details(
        youtube,
        video_ids
    )

    collected_videos = []

    for index, video in enumerate(video_details, start=1):

        snippet = video.get("snippet", {})
        statistics = video.get("statistics", {})

        video_id = video["id"]

        published_at = snippet.get("publishedAt")

        comments = []
        comment_status = "not_requested"

        if comments_per_video > 0:

            comments, comment_status = collect_comments(
                youtube,
                video_id,
                comments_per_video
            )

            # Small delay between comment requests.
            time.sleep(0.2)

        record = {

            "platform": "youtube",

            "video_id": video_id,

            "title": snippet.get("title"),
            "description": snippet.get("description"),

            "channel": snippet.get("channelTitle"),
            "channel_id": snippet.get("channelId"),

            "published_at": published_at,

            "tags": snippet.get("tags", []),
            "category_id": snippet.get("categoryId"),

            "views": int(statistics.get("viewCount", 0)),
            "likes": int(statistics.get("likeCount", 0)),
            "comments_count": int(
                statistics.get("commentCount", 0)
            ),

            "duration": video.get(
                "contentDetails", {}
            ).get("duration"),

            "comments_collected": len(comments),
            "comment_status": comment_status,
            "comments": comments,

            "link": (
                f"https://www.youtube.com/watch?v={video_id}"
            )
        }

        collected_videos.append(record)

        print(
            f"[{index}/{len(video_details)}] "
            f"Collected: {record['title'][:70]}"
        )

    return collected_videos


# ==================================================
# 4. MAIN APPLICATION
# ==================================================

def main():

    print("=" * 60)
    print("SOCMINT - YOUTUBE INTELLIGENCE COLLECTOR")
    print("=" * 60)

    keyword = input(
        "\nEnter search keyword or phrase: "
    ).strip()

    start_input = input(
        "Start date (YYYY-MM-DD): "
    ).strip()

    end_input = input(
        "End date (YYYY-MM-DD): "
    ).strip()

    max_input = input(
        "Maximum videos to collect [20]: "
    ).strip()

    comments_input = input(
        "Maximum comments per video [20, 0 to skip]: "
    ).strip()

    if not keyword:
        print("A search keyword is required.")
        return

    try:

        start_date = parse_date(start_input)
        end_date = parse_date(end_input)

        if end_date < start_date:
            raise ValueError(
                "End date cannot be earlier than start date."
            )

        end_exclusive = end_date + timedelta(days=1)

        max_videos = int(max_input) if max_input else 20

        comments_per_video = (
            int(comments_input)
            if comments_input else 20
        )

        if max_videos <= 0 or comments_per_video < 0:
            raise ValueError(
                "Invalid video or comment limit."
            )

    except ValueError as error:

        print(f"Input error: {error}")
        return

    print("\nCollection configuration:")
    print(f"Keyword: {keyword}")
    print(f"Start date: {start_date.isoformat()}")
    print(f"End date: {end_date.isoformat()}")
    print(f"Maximum videos: {max_videos}")
    print(f"Comments per video: {comments_per_video}")

    try:

        youtube = build_youtube_client()

        videos = collect_videos(
            youtube,
            keyword,
            start_date,
            end_exclusive,
            max_videos,
            comments_per_video
        )

    except HttpError as error:

        print(f"YouTube API error: {error}")
        return

    except Exception as error:

        print(f"Collection error: {error}")
        return

    # ==================================================
    # 5. JSON EXPORT
    # ==================================================

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    filename = (
        f"youtube_{safe_filename(keyword)}_"
        f"{timestamp}.json"
    )

    output_path = OUTPUT_DIR / filename

    results = {

        "topic": keyword,

        "platform": "youtube",

        "date_range": {
            "start": start_date.isoformat(),
            "end": end_date.isoformat()
        },

        "collection_configuration": {
            "max_videos": max_videos,
            "max_comments_per_video": comments_per_video
        },

        "statistics": {
            "total_videos_collected": len(videos),
            "total_comments_collected": sum(
                video["comments_collected"]
                for video in videos
            )
        },

        "videos": videos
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
    print("YOUTUBE COLLECTION COMPLETED")
    print("=" * 60)

    print(f"Videos collected: {len(videos)}")

    print(
        "Comments collected: "
        f"{results['statistics']['total_comments_collected']}"
    )

    print(f"JSON output: {output_path}")


if __name__ == "__main__":
    main()
