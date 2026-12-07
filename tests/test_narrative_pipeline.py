
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.narrative_detector import cluster_narratives


class TestNarrativePipeline(unittest.TestCase):

    def setUp(self):
        self.posts = [
            {"platform": "telegram", "content_id": "TEST001"},
            {"platform": "youtube", "content_id": "TEST002"},
            {"platform": "news", "content_id": "TEST003"},
            {"platform": "news", "content_id": "TEST004"}
        ]

        self.texts = [
            "Acme Corporation confirms ransomware attack after hackers accessed customer records.",
            "Ransomware attackers breached Acme Corporation and exposed customer records, the company confirmed.",
            "A local bakery launches a new sourdough bread product this weekend.",
            "Astronomers discover a new planet orbiting a distant star."
        ]

    def test_related_posts_form_one_narrative(self):
        clusters, noise_count = cluster_narratives(
            self.posts, self.texts
        )

        self.assertEqual(len(clusters), 1)
        self.assertEqual(len(next(iter(clusters.values()))), 2)

    def test_unrelated_posts_remain_unclustered(self):
        clusters, noise_count = cluster_narratives(
            self.posts, self.texts
        )

        self.assertEqual(noise_count, 2)


if __name__ == "__main__":
    unittest.main()
