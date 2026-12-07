
import sys
import unittest
from pathlib import Path

# Ensure the project root is available for imports
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.coordinated_activity_detector import (
    find_similar_posts,
    find_shared_urls,
    build_account_groups,
    assess_group_confidence,
)


class TestCoordinatedActivity(unittest.TestCase):

    def test_posts_within_60_minutes(self):
        posts = [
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

        self.assertEqual(len(find_similar_posts(posts)), 1)

    def test_posts_outside_60_minutes(self):
        posts = [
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

        self.assertEqual(len(find_similar_posts(posts)), 0)

    def test_shared_external_url(self):
        posts = [
            {
                "platform": "telegram",
                "content_id": "URL001",
                "author": "Account_A",
                "text": "Check this report: https://example.com/security-report",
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

        self.assertEqual(len(find_shared_urls(posts)), 1)

    def test_account_grouping(self):
        similar_pairs = [
            {
                "account_a": "Account_A",
                "account_b": "Account_B",
                "similarity": 0.95
            }
        ]

        shared_urls = [
            {
                "url": "https://example.com/security-report",
                "accounts": ["Account_B", "Account_C"],
                "post_count": 2
            }
        ]

        groups = build_account_groups(similar_pairs, shared_urls)

        self.assertEqual(len(groups), 1)
        self.assertEqual(
            set(groups[0]["accounts"]),
            {"Account_A", "Account_B", "Account_C"}
        )

    def test_confidence_assessment(self):
        direct_connections = [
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

        indirect_connections = [
            {
                "account_a": "Account_A",
                "account_b": "Account_C"
            }
        ]

        confidence = assess_group_confidence(
            direct_connections,
            indirect_connections
        )

        self.assertEqual(confidence["level"], "High")
        self.assertEqual(
            set(confidence["evidence_types"]),
            {"shared_url", "similar_content"}
        )

    def test_minimum_shared_url_evidence(self):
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

        self.assertEqual(len(find_shared_urls(one_post)), 0)
        self.assertEqual(len(find_shared_urls(two_posts)), 1)

    def test_different_wording_with_shared_vocabulary(self):
        posts = [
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

        results = find_similar_posts(posts)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["token_similarity"], 1.0)


if __name__ == "__main__":
    unittest.main()
