
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict, Counter
from difflib import SequenceMatcher

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR = PROCESSED_DIR / "analysis"

TIME_WINDOW_MINUTES = 60
SIMILARITY_THRESHOLD = 0.85
TOKEN_SIMILARITY_THRESHOLD = 0.80
MIN_SHARED_POSTS = 2


def load_latest_dataset():
    files = sorted(
        PROCESSED_DIR.glob("unified_dataset_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )

    if not files:
        raise FileNotFoundError("No unified dataset found.")

    with open(files[0], "r", encoding="utf-8") as file:
        data = json.load(file)

    return data.get("posts", []), files[0].name



def normalize_text(text):
    text = (text or "").lower()
    text = re.sub(r"https?://\S+", "", text)

    # Preserve letters from different writing systems
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)

    return " ".join(text.split())



def parse_date(value):
    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed
    except (ValueError, TypeError):
        return None


def get_account(post):
    return (
        post.get("author_id")
        or post.get("author")
        or post.get("channel")
        or "unknown"
    )


def get_text(post):
    return post.get("text") or post.get("title") or ""



def get_urls(post):
    text = get_text(post)

    # Extract URLs included in the actual post content
    urls = set(
        re.findall(r"https?://[^\s<>\"]+", text)
    )

    # Remove trailing punctuation
    urls = {
        url.rstrip(".,!?;:)")
        for url in urls
    }

    return urls



def calculate_token_similarity(text_a, text_b):
    tokens_a = set(text_a.split())
    tokens_b = set(text_b.split())

    if not tokens_a or not tokens_b:
        return 0.0

    shared_tokens = tokens_a.intersection(tokens_b)
    all_tokens = tokens_a.union(tokens_b)

    return len(shared_tokens) / len(all_tokens)


def find_similar_posts(posts):
    candidates = []

    for index, post_a in enumerate(posts):
        text_a = normalize_text(get_text(post_a))
        account_a = get_account(post_a)

        if len(text_a) < 30:
            continue

        for post_b in posts[index + 1:]:
            account_b = get_account(post_b)

            if account_a == account_b:
                continue

            text_b = normalize_text(get_text(post_b))

            if len(text_b) < 30:
                continue

            # Compare complete text and shared tokens
            character_similarity = SequenceMatcher(
                None, text_a, text_b
            ).ratio()

            token_similarity = calculate_token_similarity(
                text_a, text_b
            )

            similarity = max(
                character_similarity,
                token_similarity
            )

            if (
                character_similarity < SIMILARITY_THRESHOLD
                and token_similarity < TOKEN_SIMILARITY_THRESHOLD
            ):
                continue

            # Check publication timestamps
            date_a = parse_date(post_a.get("published_at"))
            date_b = parse_date(post_b.get("published_at"))

            if date_a is None or date_b is None:
                continue

            time_difference = abs(
                (date_a - date_b).total_seconds()
            ) / 60

            if time_difference > TIME_WINDOW_MINUTES:
                continue

            candidates.append({
                "account_a": account_a,
                "account_b": account_b,
                "platform_a": post_a.get("platform"),
                "platform_b": post_b.get("platform"),
                "content_id_a": post_a.get("content_id"),
                "content_id_b": post_b.get("content_id"),
                "similarity": round(similarity, 3),
                "character_similarity": round(
                    character_similarity, 3
                ),
                "token_similarity": round(
                    token_similarity, 3
                ),
                "time_difference_minutes": round(
                    time_difference, 2
                ),
                "url_a": post_a.get("url"),
                "url_b": post_b.get("url"),
                "reason": (
                    "Similar text detected through character "
                    "similarity or token overlap"
                )
            })

    return candidates



def find_shared_urls(posts):
    url_accounts = defaultdict(list)

    for post in posts:
        account = get_account(post)

        for url in get_urls(post):
            url_accounts[url].append({
                "account": account,
                "platform": post.get("platform"),
                "content_id": post.get("content_id"),
                "published_at": post.get("published_at")
            })

    findings = []

    
    for url, records in url_accounts.items():
        unique_accounts = sorted({
            record["account"] for record in records
        })

        # Require the minimum number of posts
        # and at least two distinct accounts
        if len(records) < MIN_SHARED_POSTS:
            continue

        if len(unique_accounts) < 2:
            continue


        findings.append({
            "url": url,
            "accounts": unique_accounts,
            "post_count": len(records),
            "evidence": records
        })

    return findings



def assess_group_confidence(direct_connections, indirect_connections):
    evidence_types = set()

    for connection in direct_connections:
        for item in connection["evidence"]:
            evidence_types.add(item["type"])

    direct_count = len(direct_connections)
    indirect_count = len(indirect_connections)

    if direct_count >= 2 and len(evidence_types) >= 2:
        level = "High"
        explanation = (
            "Multiple direct connections supported by "
            "different types of evidence."
        )

    elif direct_count >= 2:
        level = "Moderate"
        explanation = (
            "Multiple direct connections detected, "
            "but evidence diversity is limited."
        )

    elif direct_count == 1:
        level = "Low"
        explanation = (
            "Only one direct connection detected. "
            "Additional evidence is needed."
        )

    else:
        level = "Insufficient"
        explanation = (
            "No direct evidence supports coordination."
        )

    return {
        "level": level,
        "evidence_types": sorted(evidence_types),
        "explanation": explanation,
        "indirect_connections_not_counted_as_direct_evidence": indirect_count
    }

def build_account_groups(similar_posts, shared_urls):
    graph = defaultdict(set)
    evidence = defaultdict(list)

    # Record direct connections from similar content
    for item in similar_posts:
        a = item["account_a"]
        b = item["account_b"]

        if a == b:
            continue

        graph[a].add(b)
        graph[b].add(a)

        pair = tuple(sorted((a, b)))

        evidence[pair].append({
            "type": "similar_content",
            "details": item
        })

    # Record direct connections from shared URLs
    for item in shared_urls:
        accounts = item["accounts"]

        for i, account_a in enumerate(accounts):
            for account_b in accounts[i + 1:]:
                if account_a == account_b:
                    continue

                graph[account_a].add(account_b)
                graph[account_b].add(account_a)

                pair = tuple(sorted((account_a, account_b)))

                evidence[pair].append({
                    "type": "shared_url",
                    "details": {
                        "url": item["url"],
                        "post_count": item["post_count"]
                    }
                })

    visited = set()
    groups = []

    # Identify connected account groups
    for account in graph:
        if account in visited:
            continue

        stack = [account]
        component = set()

        while stack:
            current = stack.pop()

            if current in visited:
                continue

            visited.add(current)
            component.add(current)
            stack.extend(graph[current] - visited)

        if len(component) < 2:
            continue

        # Identify direct connections and their evidence
        direct_connections = []
        group_evidence = []

        for pair, items in evidence.items():
            if pair[0] in component and pair[1] in component:
                direct_connections.append({
                    "account_a": pair[0],
                    "account_b": pair[1],
                    "evidence": items
                })

                group_evidence.extend(items)

        # Identify pairs connected indirectly through other accounts
        indirect_connections = []

        accounts = sorted(component)

        for i, account_a in enumerate(accounts):
            for account_b in accounts[i + 1:]:
                pair = (account_a, account_b)

                if pair not in evidence:
                    indirect_connections.append({
                        "account_a": account_a,
                        "account_b": account_b,
                        "relationship": (
                            "Connected through one or more "
                            "other accounts; no direct evidence found"
                        )
                    })
        confidence = assess_group_confidence(
            direct_connections,
            indirect_connections
        )
        groups.append({
            "accounts": accounts,
            "account_count": len(accounts),
            "direct_connection_count": len(direct_connections),
            "indirect_connection_count": len(indirect_connections),
            "evidence_count": len(group_evidence),
            "direct_connections": direct_connections,
            "indirect_connections": indirect_connections,
            "confidence_assessment": confidence,
            "assessment": (
                "Potential coordination - requires manual review"
            )
        })

    return groups



def main(dataset_path=None, output_dir=None):
    if dataset_path is None:
        posts, source_file = load_latest_dataset()
    else:
        dataset_path = Path(dataset_path)

        with open(dataset_path, "r", encoding="utf-8") as file:
            dataset = json.load(file)

        posts = dataset.get("posts", [])
        source_file = dataset_path.name

    print(f"Loaded {len(posts)} posts from {source_file}")
    print("Checking for similar content and shared URLs...")
    account_counts = Counter(
        get_account(post) for post in posts
    )

    unique_accounts = len(account_counts)

    repeated_accounts = {
        account: count
        for account, count in account_counts.items()
        if count > 1
    }

    print(f"Unique accounts: {unique_accounts}")
    print(f"Accounts with multiple posts: {len(repeated_accounts)}")
    similar_posts = find_similar_posts(posts)
    shared_urls = find_shared_urls(posts)

    groups = build_account_groups(
        similar_posts,
        shared_urls
    )

    report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "Coordinated Activity Detection",
        "source_file": source_file,
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "settings": {
            "similarity_threshold": SIMILARITY_THRESHOLD,
            "time_window_minutes": TIME_WINDOW_MINUTES,
            "token_similarity_threshold": TOKEN_SIMILARITY_THRESHOLD,
            "minimum_shared_posts": MIN_SHARED_POSTS
        },
        "statistics": {
            "posts_analyzed": len(posts),
            "similar_content_pairs": len(similar_posts),
            "shared_urls": len(shared_urls),
            "potential_coordination_groups": len(groups)
        },
        "account_coverage": {
        "unique_accounts": unique_accounts,
        "accounts_with_multiple_posts": len(repeated_accounts),
        "repeated_account_details": repeated_accounts,
        "assessment": (
            "Limited repeated-account activity. "
            "The dataset is insufficient to establish "
            "the presence or absence of coordinated behavior."
        )
    },
        "similar_content": similar_posts,
        "shared_urls": shared_urls,
        "coordination_groups": groups,
        "limitations": [
            "Similar content does not prove coordination.",
            "Shared URLs may be common in legitimate discussions.",
            "Small datasets may produce unreliable patterns.",
            "Account identifiers represent platform accounts or channels, not verified individual identities.",
            "Text similarity relies on lexical overlap and may miss paraphrased or cross-language content.",
            "Confidence assessments are heuristic and are not statistical probabilities.",
            "Timing and account history require additional analysis."
        ]
    }

    run_output_dir = (
        Path(output_dir)
        if output_dir is not None
        else OUTPUT_DIR
    )

    run_output_dir.mkdir(parents=True, exist_ok=True)

    output_file = run_output_dir / (
        f"coordination_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print("\nCOORDINATED ACTIVITY ANALYSIS COMPLETED")
    print("=" * 45)
    print(f"Posts analyzed: {len(posts)}")
    print(f"Similar content pairs: {len(similar_posts)}")
    print(f"Shared URLs: {len(shared_urls)}")
    print(f"Potential groups: {len(groups)}")
    print(f"\nJSON report: {output_file}")

    return report

if __name__ == "__main__":
    main()
