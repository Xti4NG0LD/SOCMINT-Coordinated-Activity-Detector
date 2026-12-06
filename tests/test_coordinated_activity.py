import sys
from pathlib import Path
from difflib import SequenceMatcher

# Add the project root to Python's import path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.coordinated_activity_detector import find_similar_posts

# Scenario 1: Same content, posted 30 minutes apart
posts_within_window = [
    {
        "platform": "telegram",
        "content_id": "TEST001",
        "author": "Account_A",
        "text": "Acme Corporation confirms a ransomware attack affecting customer records.",
        "published_at": "2026-12-06T10:00:00+00:00",
        "url": "https://t.me/test/1"
    },
    {
        "platform": "youtube",
        "content_id": "TEST002",
        "author": "Account_B",
        "text": "Acme Corporation confirms a ransomware attack affecting customer records.",
        "published_at": "2026-12-06T10:30:00+00:00",
        "url": "https://youtube.com/watch?v=test"
    }
]

# Scenario 2: Same content, posted 2 hours apart
posts_outside_window = [
    {
        "platform": "telegram",
        "content_id": "TEST003",
        "author": "Account_C",
        "text": "Acme Corporation confirms a ransomware attack affecting customer records.",
        "published_at": "2026-12-06T10:00:00+00:00",
        "url": "https://t.me/test/3"
    },
    {
        "platform": "youtube",
        "content_id": "TEST004",
        "author": "Account_D",
        "text": "Acme Corporation confirms a ransomware attack affecting customer records.",
        "published_at": "2026-12-06T12:00:00+00:00",
        "url": "https://youtube.com/watch?v=test2"
    }
]

print("TEST 1: Posts within 60 minutes")
results_1 = find_similar_posts(posts_within_window)
print(f"Matches found: {len(results_1)}")

print("\nTEST 2: Posts outside 60 minutes")
results_2 = find_similar_posts(posts_outside_window)
print(f"Matches found: {len(results_2)}")

print("\nEXPECTED RESULTS:")
print("Test 1: 1 match")
print("Test 2: 0 matches")

from analysis.coordinated_activity_detector import find_shared_urls

shared_url_posts = [
    {
        "platform": "telegram",
        "content_id": "URL001",
        "author": "Account_A",
        "text": "Check this security report: https://example.com/security-report",
        "published_at": "2026-12-06T10:00:00+00:00",
        "url": "https://t.me/test/1"
    },
    {
        "platform": "youtube",
        "content_id": "URL002",
        "author": "Account_B",
        "text": "Important security report: https://example.com/security-report",
        "published_at": "2026-12-06T10:10:00+00:00",
        "url": "https://youtube.com/watch?v=test"
    }
]

print("\nTEST 3: Different accounts sharing the same external URL")

url_results = find_shared_urls(shared_url_posts)

print(f"Shared URLs detected: {len(url_results)}")
print("Expected result: 1")

from analysis.coordinated_activity_detector import build_account_groups

test_similar_pairs = [
    {
        "account_a": "Account_A",
        "account_b": "Account_B",
        "similarity": 0.95
    }
]

test_shared_urls = [
    {
        "url": "https://example.com/security-report",
        "accounts": ["Account_B", "Account_C"],
        "post_count": 2
    }
]

print("\nTEST 4: Account grouping")

groups = build_account_groups(
    test_similar_pairs,
    test_shared_urls
)

print(f"Groups detected: {len(groups)}")

for group in groups:
    print("Accounts:", group["accounts"])
    print("Evidence count:", group["evidence_count"])
    print("Direct connections:", group["direct_connection_count"])
    print("Indirect connections:", group["indirect_connection_count"])

print("Expected: 1 group containing Account_A, Account_B, Account_C")

from analysis.coordinated_activity_detector import assess_group_confidence

print("\nTEST 5: Confidence assessment")

test_direct_connections = [
    {
        "account_a": "Account_A",
        "account_b": "Account_B",
        "evidence": [
            {"type": "similar_content", "details": {}},
            {"type": "shared_url", "details": {}}
        ]
    },
    {
        "account_a": "Account_B",
        "account_b": "Account_C",
        "evidence": [
            {"type": "similar_content", "details": {}}
        ]
    }
]

test_indirect_connections = [
    {
        "account_a": "Account_A",
        "account_b": "Account_C"
    }
]

confidence = assess_group_confidence(
    test_direct_connections,
    test_indirect_connections
)

print("Confidence level:", confidence["level"])
print("Evidence types:", confidence["evidence_types"])
print("Expected confidence: High")

assert confidence["level"] == "High"
assert len(confidence["evidence_types"]) == 2

print("TEST 5 PASSED")

print("\nTEST 6: Minimum shared URL evidence")

one_post = [
    {
        "platform": "telegram",
        "content_id": "URL003",
        "author": "Account_A",
        "text": "Check this report: https://example.com/report",
        "url": "https://t.me/test/3"
    }
]

two_posts = [
    {
        "platform": "telegram",
        "content_id": "URL004",
        "author": "Account_A",
        "text": "Check this report: https://example.com/report",
        "url": "https://t.me/test/4"
    },
    {
        "platform": "youtube",
        "content_id": "URL005",
        "author": "Account_B",
        "text": "Important report: https://example.com/report",
        "url": "https://youtube.com/watch?v=test3"
    }
]

result_one = find_shared_urls(one_post)
result_two = find_shared_urls(two_posts)

print("One post detected:", len(result_one))
print("Two posts detected:", len(result_two))

assert len(result_one) == 0
assert len(result_two) == 1

print("TEST 6 PASSED")

print("\nTEST 7: Different wording with shared vocabulary")

from analysis.coordinated_activity_detector import find_similar_posts

different_wording_posts = [
    {
        "platform": "telegram",
        "content_id": "TEST007",
        "author": "Account_A",
        "text": "Acme Corporation confirms ransomware attack affecting customer records and sensitive business information.",
        "published_at": "2026-12-06T10:00:00+00:00",
        "url": "https://t.me/test/7"
    },
    {
        "platform": "youtube",
        "content_id": "TEST008",
        "author": "Account_B",
        "text": "Sensitive business information and customer records, affecting ransomware attack, confirms Acme Corporation.",
        "published_at": "2026-12-06T10:20:00+00:00",
        "url": "https://youtube.com/watch?v=test8"
    }
]
from analysis.coordinated_activity_detector import (
    normalize_text,
    calculate_token_similarity,
    SIMILARITY_THRESHOLD,
    TOKEN_SIMILARITY_THRESHOLD
)

text_a = normalize_text(different_wording_posts[0]["text"])
text_b = normalize_text(different_wording_posts[1]["text"])

print("\nDEBUG: Similarity diagnostics")
print("Text A:", text_a)
print("Text B:", text_b)
print(
    "Character similarity:",
    SequenceMatcher(None, text_a, text_b).ratio()
)
print(
    "Token similarity:",
    calculate_token_similarity(text_a, text_b)
)
print("Character threshold:", SIMILARITY_THRESHOLD)
print("Token threshold:", TOKEN_SIMILARITY_THRESHOLD)
similarity_results = find_similar_posts(different_wording_posts)

print("Matches found:", len(similarity_results))
print("Expected result: 1")

if similarity_results:
    print("Similarity:", similarity_results[0]["similarity"])
    print("Character similarity:", similarity_results[0]["character_similarity"])
    print("Token similarity:", similarity_results[0]["token_similarity"])

assert len(similarity_results) == 1

print("TEST 7 PASSED")
