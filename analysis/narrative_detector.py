
import json
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter, defaultdict

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.feature_extraction.text import (
    TfidfVectorizer,
    ENGLISH_STOP_WORDS
)
from sentence_transformers import SentenceTransformer


# ==========================================
# SO C M I N T - NARRATIVE DETECTION ENGINE
# ==========================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_DIR / "data" / "processed"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed" / "analysis"

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

# Similarity threshold: lower distance means more similar.
CLUSTER_EPS = 0.35


def load_latest_dataset():
    """Load the most recently generated unified dataset."""

    files = list(RAW_DATA_DIR.glob("unified_dataset_*.json"))

    if not files:
        raise FileNotFoundError(
            "No unified dataset found in data/processed/"
        )

    latest_file = max(files, key=lambda f: f.stat().st_mtime)

    print(f"Loading dataset: {latest_file.name}")

    with open(latest_file, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    return dataset, latest_file.name


def extract_post_text(post):
    """Combine available text fields into one analysis document."""

    fields = [
        post.get("title"),
        post.get("text"),
        post.get("description"),
    ]

    tags = post.get("tags", [])

    if isinstance(tags, list):
        fields.extend(tags)

    text = " ".join(
        str(field).strip()
        for field in fields
        if field and str(field).strip()
    )

    return " ".join(text.split())



def get_keywords(texts, top_n=6):
    """Extract meaningful keywords using TF-IDF and combined stop words."""

    if not texts:
        return []

    custom_stop_words = {
        "cyber", "cybersecurity", "crime", "security",
        "hacker", "hackers", "hacking", "attack", "attacks",
        "online", "technology", "digital", "internet",
        "think", "click", "stay", "welcome", "subscribe",
        "channel", "channels", "video", "videos", "shorts",
        "watch", "like", "share", "follow", "today",
        "best", "tips", "guide", "learn", "know",
        "stories", "before", "alert", "secure", "secured", "safely", "safety"
    }

    combined_stop_words = ENGLISH_STOP_WORDS.union(
        custom_stop_words
    )

    try:
        vectorizer = TfidfVectorizer(
            stop_words=list(combined_stop_words),
            ngram_range=(1, 2),
            max_features=1000,
            min_df=1,
            max_df=0.85
        )

        matrix = vectorizer.fit_transform(texts)

        scores = np.asarray(matrix.mean(axis=0)).ravel()
        terms = vectorizer.get_feature_names_out()

        ranked = scores.argsort()[::-1]

        keywords = []

        for index in ranked:
            if scores[index] <= 0:
                continue

            term = terms[index]

            keywords.append(term)

            if len(keywords) >= top_n:
                break

        return keywords

    except ValueError:
        return []



def has_shared_claim_anchors(text_a, text_b):
    """
    Check whether two posts share distinctive terms
    rather than only general cybersecurity vocabulary.
    """
    import re

    generic_terms = {
        "cyber", "cybersecurity", "security", "hacker",
        "hackers", "hacking", "attack", "attacks",
        "ransomware", "malware", "password", "data",
        "breach", "threat", "technology", "online",
        "system", "systems", "the", "and", "for",
        "with", "from", "this", "that", "your",
        "you", "are", "was", "were", "has", "have",
        "into", "about", "more", "their", "they",
        "что", "это", "для", "или", "как", "при"
    }

    def extract_terms(text):
        words = re.findall(r"[^\W_]+", text.lower())

        return {
            word for word in words
            if len(word) >= 4
            and word not in generic_terms
        }

    terms_a = extract_terms(text_a)
    terms_b = extract_terms(text_b)

    shared_terms = terms_a.intersection(terms_b)

    # Shared CVE identifiers are strong incident anchors.
    cves_a = set(re.findall(
        r"CVE-\d{4}-\d+", text_a.upper()
    ))
    cves_b = set(re.findall(
        r"CVE-\d{4}-\d+", text_b.upper()
    ))

    if cves_a.intersection(cves_b):
        return True

    return len(shared_terms) >= 2


def cluster_narratives(posts, texts):
    """Group semantically similar posts using multilingual embeddings."""

    print("\nLoading multilingual language model...")

    model = SentenceTransformer(MODEL_NAME)

    print("Generating text embeddings...")

    embeddings = model.encode(
        texts,
        show_progress_bar=True,
        normalize_embeddings=True
    )

    # ======================================
    # SIMILARITY ANALYSIS
    # ======================================

    from sklearn.metrics.pairwise import cosine_similarity

    similarity_matrix = cosine_similarity(embeddings)

    print("\nTOP SIMILAR POST PAIRS")
    print("=" * 50)

    pairs = []

    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            pairs.append((
                similarity_matrix[i][j],
                i,
                j
            ))

    pairs.sort(reverse=True)

    for score, i, j in pairs[:10]:
        print(f"\nSimilarity: {score:.3f}")
        print(f"POST A: {texts[i][:180]}")
        print(f"POST B: {texts[j][:180]}")
        print("-" * 50)

    # ======================================
    # NARRATIVE CLUSTERING
    # ======================================

    print("\nClustering related posts...")

    clusterer = DBSCAN(
        eps=CLUSTER_EPS,
        min_samples=2,
        metric="cosine"
    )

    labels = clusterer.fit_predict(embeddings)

    
    clusters = defaultdict(list)
    noise_count = 0

    # Group DBSCAN candidate clusters first.
    candidate_clusters = defaultdict(list)

    for index, label in enumerate(labels):
        if label == -1:
            noise_count += 1
            continue

        candidate_clusters[label].append({
            "post": posts[index],
            "text": texts[index]
        })

    # Validate relationships between posts.
    narrative_number = 1

    for label, records in candidate_clusters.items():

        adjacency = defaultdict(set)

        for i in range(len(records)):
            for j in range(i + 1, len(records)):

                if has_shared_claim_anchors(
                    records[i]["text"],
                    records[j]["text"]
                ):
                    adjacency[i].add(j)
                    adjacency[j].add(i)

        # Find connected groups of validated posts.
        visited = set()

        for start in range(len(records)):

            if start in visited:
                continue

            stack = [start]
            component = []

            while stack:
                current = stack.pop()

                if current in visited:
                    continue

                visited.add(current)
                component.append(current)

                stack.extend(
                    adjacency[current] - visited
                )

            if len(component) >= 2:
                cluster_id = f"narrative_{narrative_number}"
                clusters[cluster_id] = [
                    records[i] for i in component
                ]
                narrative_number += 1

            else:
                noise_count += 1

    return clusters, noise_count





def analyze_cluster(cluster_id, records):
    """Generate statistics, timeline, and origin indicators for a narrative."""

    posts = [record["post"] for record in records]
    texts = [record["text"] for record in records]

    platform_counts = Counter()
    timeline = Counter()
    dated_posts = []

    for record in records:
        post = record["post"]
        platform = post.get("platform", "unknown")
        platform_counts[platform] += 1

        published_at = post.get("published_at")

        if published_at:
            try:
                timestamp = datetime.fromisoformat(
                    published_at.replace("Z", "+00:00")
                )

                # Normalize timezone-aware and naive timestamps to UTC.
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                else:
                    timestamp = timestamp.astimezone(timezone.utc)

                timeline[timestamp.date().isoformat()] += 1

                dated_posts.append({
                    "timestamp": timestamp,
                    "post": post,
                    "text": record["text"]
                })

            except (ValueError, TypeError, AttributeError):
                pass

    # Sort by publication time to identify the earliest observed post.
    dated_posts.sort(key=lambda item: item["timestamp"])

    earliest_post = None
    platform_spread = []

    if dated_posts:
        first = dated_posts[0]
        first_post = first["post"]

        earliest_post = {
            "published_at": first["timestamp"].isoformat(),
            "platform": first_post.get("platform"),
            "author": first_post.get("author"),
            "content_id": first_post.get("content_id"),
            "text": first["text"],
            "url": first_post.get("url")
        }

        # Show the chronological appearance of this narrative
        # across the platforms represented in the collected dataset.
        seen_platforms = set()

        for item in dated_posts:
            post = item["post"]
            platform = post.get("platform", "unknown")

            if platform not in seen_platforms:
                seen_platforms.add(platform)

                platform_spread.append({
                    "platform": platform,
                    "first_observed_at": item["timestamp"].isoformat(),
                    "author": post.get("author"),
                    "content_id": post.get("content_id"),
                    "url": post.get("url")
                })

    return {
        "narrative_id": cluster_id,
        "post_count": len(posts),
        "keywords": get_keywords(texts),
        "platform_breakdown": dict(platform_counts),
        "volume_over_time": dict(sorted(timeline.items())),

        "origin_analysis": {
            "earliest_observed_post": earliest_post,
            "platform_spread": platform_spread,
            "interpretation": (
                "Chronological observations from the collected dataset. "
                "The earliest observed post is not necessarily the original "
                "source of the narrative."
            )
        },

        "posts": [
            {
                "platform": post.get("platform"),
                "content_id": post.get("content_id"),
                "author": post.get("author"),
                "published_at": post.get("published_at"),
                "text": record["text"],
                "url": post.get("url")
            }
            for record in records
            for post in [record["post"]]
        ]
    }



def main(dataset_path=None, output_dir=None):

    print("=" * 55)
    print("SOCMINT - NARRATIVE DETECTION ENGINE")
    print("=" * 55)

    if dataset_path is None:
        dataset, source_file = load_latest_dataset()
    else:
        dataset_path = Path(dataset_path)

        with open(dataset_path, "r", encoding="utf-8") as file:
            dataset = json.load(file)

        source_file = dataset_path.name

    run_output_dir = (
        Path(output_dir)
        if output_dir is not None
        else OUTPUT_DIR
    )

    run_output_dir.mkdir(parents=True, exist_ok=True)

    posts = dataset.get("posts", [])

    # Ignore records without usable text.
    valid_posts = []
    texts = []

    for post in posts:
        text = extract_post_text(post)

        if text:
            valid_posts.append(post)
            texts.append(text)

    if not texts:
        print("No usable post text found.")
        return

    print(f"\nTotal source posts: {len(posts)}")
    print(f"Posts available for analysis: {len(texts)}")

    clusters, noise_count = cluster_narratives(
        valid_posts,
        texts
    )

    narrative_results = []

    for cluster_id, records in clusters.items():
        narrative = analyze_cluster(cluster_id, records)
        narrative_results.append(narrative)

    narrative_results.sort(
        key=lambda item: item["post_count"],
        reverse=True
    )
    # Collect posts that were not assigned to a narrative
    clustered_ids = {
        (record.get("platform"), record.get("content_id"))
        for records in clusters.values()
        for record in records
    }

    individual_posts = [
        {
            "platform": post.get("platform"),
            "content_id": post.get("content_id"),
            "author": post.get("author"),
            "text": post.get("text"),
            "published_at": post.get("published_at"),
            "url": post.get("url")
        }
        for post in posts
        if (post.get("platform"), post.get("content_id")) not in clustered_ids
    ]
    
    # ======================================
    # OVERALL PLATFORM AND TIMELINE STATISTICS
    # ======================================

    overall_platform_counts = Counter()
    overall_timeline = Counter()

    for post in posts:
        platform = post.get("platform", "unknown")
        overall_platform_counts[platform] += 1

        published_at = post.get("published_at")

        if published_at:
            try:
                timestamp = datetime.fromisoformat(
                    published_at.replace("Z", "+00:00")
                )

                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=timezone.utc)
                else:
                    timestamp = timestamp.astimezone(timezone.utc)

                overall_timeline[
                    timestamp.date().isoformat()
                ] += 1

            except (ValueError, TypeError, AttributeError):
                pass

    report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "Narrative Detection",
        "source_file": source_file,
        "analysis_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "statistics": {
            "total_source_posts": len(posts),
            "platform_breakdown": dict(overall_platform_counts),
            "volume_over_time": dict(sorted(overall_timeline.items())),
            "analyzed_posts": len(valid_posts),
            "narrative_clusters": sum(
                1 for item in narrative_results
                if item["narrative_id"].startswith("narrative_")
            ),
            "individual_posts": noise_count,
            "total_groups": len(narrative_results)
        },
        "narratives": narrative_results,
        "individual_posts": individual_posts
    }

    output_file = run_output_dir / (
        f"narrative_report_"
        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 55)
    print("NARRATIVE ANALYSIS COMPLETED")
    print("=" * 55)

    print(f"Posts analyzed: {len(valid_posts)}")
    print(f"Narrative clusters: {report['statistics']['narrative_clusters']}")
    print(f"Unclustered posts: {noise_count}")

    print("\nDetected narratives:")

    for narrative in narrative_results:
        print(f"\n{narrative['narrative_id']}")
        print(f"Posts: {narrative['post_count']}")
        print(f"Keywords: {', '.join(narrative['keywords'])}")

    print(f"\nJSON report: {output_file}")

    return report

if __name__ == "__main__":
    main()


# ==========================================
# TEMPORARY NARRATIVE VALIDATION TEST
# ==========================================

print("\nTESTING NARRATIVE VALIDATION")
print("=" * 45)

# Two posts about the same fictional incident
post_a = """
Acme Corporation confirms ransomware attack.
Customer records were exposed after hackers
compromised its internal network.
"""

post_b = """
Hackers breached Acme Corporation in a
ransomware incident, exposing customer records.
"""

# Two unrelated posts
post_c = """
1Password investigates unauthorized access
to its internal corporate systems.
"""

post_d = """
A security researcher explains how MFA
protects accounts against credential theft.
"""

print(
    "Same incident:",
    has_shared_claim_anchors(post_a, post_b)
)

print(
    "Unrelated incidents:",
    has_shared_claim_anchors(post_c, post_d)
)
