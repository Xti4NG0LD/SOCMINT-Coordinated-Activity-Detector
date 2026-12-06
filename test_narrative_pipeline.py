
from analysis.narrative_detector import cluster_narratives

# Two posts about the SAME fictional cyber incident
same_incident_posts = [
    {
        "platform": "telegram",
        "content_id": "TEST001"
    },
    {
        "platform": "youtube",
        "content_id": "TEST002"
    }
]

# Two unrelated posts
texts = [
    "Acme Corporation confirms ransomware attack after hackers accessed customer records.",

    "Ransomware attackers breached Acme Corporation and exposed customer records, the company confirmed.",

    "A local bakery launches a new sourdough bread product this weekend.",

    "Astronomers discover a new planet orbiting a distant star."
]

print("\nTESTING COMPLETE NARRATIVE PIPELINE")
print("=" * 50)

clusters, noise_count = cluster_narratives(
    same_incident_posts + [
        {"platform": "news", "content_id": "TEST003"},
        {"platform": "news", "content_id": "TEST004"}
    ],
    texts
)

print("\nTEST RESULTS")
print("=" * 50)

print("Narrative clusters:", len(clusters))
print("Unclustered posts:", noise_count)

for cluster_id, records in clusters.items():
    print(f"\n{cluster_id}")
    print("Posts:", len(records))

    for record in records:
        print(
            record["post"]["content_id"],
            record["post"]["platform"]
        )
