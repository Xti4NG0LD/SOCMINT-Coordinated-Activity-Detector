
import json
from pathlib import Path
from datetime import datetime, timezone

from analysis.narrative_detector import main as run_narrative_detection
from analysis.coordinated_activity_detector import main as run_coordination_detection


ANALYSIS_DIR = Path("data/processed/analysis")


def load_latest_report(pattern):
    files = list(ANALYSIS_DIR.glob(pattern))

    if not files:
        raise FileNotFoundError(
            f"No report found matching: {pattern}"
        )

    latest_file = max(files, key=lambda file: file.stat().st_mtime)

    with open(latest_file, "r", encoding="utf-8") as file:
        return json.load(file)


def create_combined_report():
    print("\nCombining analysis reports...")

    narrative_report = load_latest_report("narrative_report_*.json")
    coordination_report = load_latest_report("coordination_report_*.json")

    combined_report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "Combined Analysis",
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),

        "source_file": narrative_report.get("source_file"),

        "executive_summary": {
            "posts_analyzed": narrative_report["statistics"]["analyzed_posts"],
            "narrative_clusters": narrative_report["statistics"]["narrative_clusters"],
            "individual_posts": narrative_report["statistics"]["individual_posts"],
            "unique_accounts": coordination_report["account_coverage"]["unique_accounts"],
            "similar_content_pairs": coordination_report["statistics"]["similar_content_pairs"],
            "shared_urls": coordination_report["statistics"]["shared_urls"],
            "potential_coordination_groups": coordination_report["statistics"]["potential_coordination_groups"]
        },

        "narrative_analysis": narrative_report,

        "coordinated_activity_analysis": coordination_report
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_file = ANALYSIS_DIR / f"combined_report_{timestamp}.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(combined_report, file, indent=4, ensure_ascii=False)

    print("\nCOMBINED ANALYSIS COMPLETED")
    print("=" * 45)
    print(f"Posts analyzed: {combined_report['executive_summary']['posts_analyzed']}")
    print(f"Narrative clusters: {combined_report['executive_summary']['narrative_clusters']}")
    print(f"Unique accounts: {combined_report['executive_summary']['unique_accounts']}")
    print(f"Coordination groups: {combined_report['executive_summary']['potential_coordination_groups']}")
    print(f"\nCombined JSON report: {output_file.resolve()}")


def main():
    print("=" * 55)
    print("SOCMINT COORDINATED ACTIVITY DETECTOR")
    print("=" * 55)

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

    print("\n[1/2] Running narrative detection...")
    run_narrative_detection()

    print("\n[2/2] Running coordinated activity detection...")
    run_coordination_detection()

    create_combined_report()


if __name__ == "__main__":
    main()
