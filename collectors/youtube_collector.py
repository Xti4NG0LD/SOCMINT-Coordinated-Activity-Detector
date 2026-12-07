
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


# ==================================================
# 2. HELPER FUNCTIONS
# ==================================================

def parse_date(value):
    try:
        return datetime.strptime(
            value.strip(), "%Y-%m-%d"
        ).replace(tzinfo=timezone.utc)

    except ValueError:
        raise ValueError(
            f"Invalid date: {value}. Use YYYY-MM-DD."
        )


def safe_filename(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", value)
    return value[:60] or "youtube"


def build_youtube_client():
    return build(
        "youtube",
        "v3",
        developerKey=API_KEY,
        cache_discovery=False
    )


# ==================================================
# 3. VIDEO SEARCH WITH COVERAGE TRACKING
# ==================================================

def search_videos(
    youtube,
    keyword,
    start_date,
    end_exclusive,
    max_videos
):
    video_ids = []
    pages_requested = 0
    next_page_token = None
    api_total_results = None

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

        pages_requested += 1

        page_info = response.get("pageInfo", {})
        api_total_results = response.get(
            "pageInfo", {}
        ).get("totalResults")

        for item in response.get("items", []):

            video_id = item.get("id", {}).get("videoId")

            if video_id and video_id not in video_ids:
                video_ids.append(video_id)

        next_page_token = response.get("nextPageToken")

        if not next_page_token:
            break

    # True means the requested limit was reached AND
    # the API indicated that another page was available.
    more_results_available = bool(next_page_token)

    search_limit_reached = (
        len(video_ids) >= max_videos
        and more_results_available
    )

    return {
        "video_ids": video_ids,
        "pages_requested": pages_requested,
        "api_total_results_estimate": api_total_results,
        "more_results_available": more_results_available,
        "search_limit_reached": search_limit_reached
    }


# ==================================================
# 4. VIDEO DETAILS
# ==================================================

def get_video_details(youtube, video_ids):

    videos = []

    for index in range(0, len(video_ids), 50):

        batch = video_ids[index:index + 50]

        response = youtube.videos().list(
            part="snippet,statistics,contentDetails",
            id=",".join(batch)
        ).execute()

        videos.extend(response.get("items", []))

    return videos


# ==================================================
# 5. COMMENT COLLECTION
# ==================================================

def get_error_reason(error):

    try:
        payload = json.loads(error.content.decode("utf-8"))

        errors = payload.get(
            "error", {}
        ).get("errors", [])

        if errors:
            return errors[0].get("reason", "")

    except (ValueError, AttributeError, TypeError):
        pass

    return ""


def collect_comments(youtube, video_id, max_comments=20):

    comments = []

    if max_comments == 0:
        return comments, "not_requested", None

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

        if comments:
            status = "available_with_comments"
        else:
            status = "available_no_comments"

        return comments, status, None

    except HttpError as error:

        reason = get_error_reason(error)

        if reason == "commentsDisabled":
            status = "disabled"
        else:
            status = "unavailable"

        return comments, status, {
            "http_status": error.resp.status,
            "reason": reason or "unknown",
            "message": str(error)
        }


# ==================================================
# 6. VIDEO COLLECTION ENGINE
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

    search_result = search_videos(
        youtube,
        keyword,
        start_date,
        end_exclusive,
        max_videos
    )

    video_ids = search_result["video_ids"]

    print(f"Videos discovered: {len(video_ids)}")
    print(
        "Search pages requested: "
        f"{search_result['pages_requested']}"
    )

    if not video_ids:
        return [], search_result, []

    video_details = get_video_details(
        youtube,
        video_ids
    )

    collected_videos = []
    collection_errors = []

    for index, video in enumerate(video_details, start=1):

        snippet = video.get("snippet", {})
        statistics = video.get("statistics", {})

        video_id = video["id"]

        comments, comment_status, comment_error = (
            collect_comments(
                youtube,
                video_id,
                comments_per_video
            )
        )

        if comment_error:
            collection_errors.append({
                "video_id": video_id,
                "stage": "comments",
                **comment_error
            })

        record = {
            "platform": "youtube",
            "video_id": video_id,

            "title": snippet.get("title"),
            "description": snippet.get("description"),

            "channel": snippet.get("channelTitle"),
            "channel_id": snippet.get("channelId"),

            "published_at": snippet.get("publishedAt"),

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

        time.sleep(0.2)

    return collected_videos, search_result, collection_errors


# ==================================================
# 7. MAIN APPLICATION
# ==================================================

def main(
    keyword=None,
    start_input=None,
    end_input=None,
    max_input=None,
    comments_input=None,
    output_dir=None
):

    print("=" * 60)
    print("SOCMINT - YOUTUBE INTELLIGENCE COLLECTOR v1.3")
    print("=" * 60)

    if keyword is None:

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

        if max_videos <= 0:
            raise ValueError(
                "Maximum videos must be greater than zero."
            )

        if comments_per_video < 0:
            raise ValueError(
                "Comment limit cannot be negative."
            )

    except ValueError as error:

        print(f"Input error: {error}")
        return

    print("\nCollection configuration:")
    print(f"Keyword: {keyword}")
    print(f"Start date: {start_date.isoformat()}")
    print(f"End date: {end_date.isoformat()}")
    print(f"API end boundary: {end_exclusive.isoformat()}")
    print(f"Maximum videos: {max_videos}")
    print(f"Comments per video: {comments_per_video}")

    collection_errors = []

    try:

        youtube = build_youtube_client()

        videos, search_result, collection_errors = (
            collect_videos(
                youtube,
                keyword,
                start_date,
                end_exclusive,
                max_videos,
                comments_per_video
            )
        )

    except HttpError as error:

        print(f"YouTube API error: {error}")

        print("\nCollection failed. Check your API key,")
        print("API quota, and project configuration.")
        return

    except Exception as error:

        print(f"Collection error: {error}")
        return

    # ==================================================
    # 8. COLLECTION COVERAGE REPORT
    # ==================================================

    total_comments = sum(
        video["comments_collected"]
        for video in videos
    )

    failed_comment_requests = sum(
        1 for video in videos
        if video["comment_status"] in [
            "disabled", "unavailable"
        ]
    )

    if not videos and collection_errors:
        collection_status = "failed"
    elif collection_errors:
        collection_status = "completed_with_warnings"
    else:
        collection_status = "completed"

    # ==================================================
    # 9. JSON EXPORT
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
        f"youtube_{safe_filename(keyword)}_"
        f"{timestamp}.json"
    )

    output_path = run_output_dir / filename

    results = {

        "topic": keyword,

        "platform": "youtube",

        "date_range": {
            "requested_start": start_date.isoformat(),
            "requested_end": end_date.isoformat(),
            "api_published_after": start_date.isoformat(),
            "api_published_before_exclusive": (
                end_exclusive.isoformat()
            )
        },

        "collection_configuration": {
            "max_videos": max_videos,
            "max_comments_per_video": comments_per_video
        },

        "coverage": {
            "total_videos_collected": len(videos),
            "total_comments_collected": total_comments,

            "search_pages_requested": (
                search_result["pages_requested"]
            ),

            "api_total_results_estimate": (
                search_result["api_total_results_estimate"]
            ),

            "search_limit_reached": (
                search_result["search_limit_reached"]
            ),

            "more_results_available": (
                search_result["more_results_available"]
            ),

            "failed_comment_requests": (
                failed_comment_requests
            ),

            "collection_status": collection_status
        },

        "errors": collection_errors,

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
    # 10. COLLECTION SUMMARY
    # ==================================================

    print("\n" + "=" * 60)
    print("YOUTUBE COLLECTION COMPLETED")
    print("=" * 60)

    print(f"Videos collected: {len(videos)}")
    print(f"Comments collected: {total_comments}")

    print(
        "Search limit reached: "
        f"{search_result['search_limit_reached']}"
    )

    print(
        "More search results available: "
        f"{search_result['more_results_available']}"
    )

    print(
        "Failed comment requests: "
        f"{failed_comment_requests}"
    )

    print(f"Collection status: {collection_status}")

    print(f"\nJSON output: {output_path}")

    return output_path, results

if __name__ == "__main__":
    main()
