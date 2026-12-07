
import json
import re
from pathlib import Path
from datetime import datetime, timezone

from analysis.narrative_detector import main as run_narrative_detection
from analysis.coordinated_activity_detector import main as run_coordination_detection
from analysis.claim_verifier import verify_claim


ANALYSIS_DIR = Path("data/processed/analysis")

CVE_PATTERN = re.compile(r"CVE-\d{4}-\d{4,}", re.IGNORECASE)


def load_latest_report(pattern):
    files = list(ANALYSIS_DIR.glob(pattern))

    if not files:
        raise FileNotFoundError(
            f"No report found matching: {pattern}"
        )

    latest_file = max(files, key=lambda file: file.stat().st_mtime)

    with open(latest_file, "r", encoding="utf-8") as file:
        return json.load(file)


def save_report(report, filename_prefix, output_dir=None):
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    target_dir = (
        Path(output_dir)
        if output_dir is not None
        else ANALYSIS_DIR
    )

    target_dir.mkdir(parents=True, exist_ok=True)

    output_file = target_dir / f"{filename_prefix}_{timestamp}.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print(f"Saved report: {output_file}")
    return output_file


def run_claim_verification(misinformation_report, output_dir=None):
    print("\nRunning evidence-based claim verification...")

    verification_results = []
    evidence_cache = {}

    for post in misinformation_report.get("claim_extraction_results", []):
        for claim_data in post.get("extracted_claims", []):
            claim_text = claim_data.get("claim_text", "")
            match = CVE_PATTERN.search(claim_text)

            if not match:
                continue

            cve_id = match.group(0).upper()

            print(f"\nVerifying: {cve_id}")
            print(f"Claim: {claim_text}")

            try:
                # Reuse the NVD evidence for repeated CVE identifiers.
                if cve_id not in evidence_cache:
                    result = verify_claim(claim_text)
                    evidence_cache[cve_id] = result
                else:
                    # Recheck the new claim against the cached source.
                    from analysis.claim_verifier import ask_ollama

                    cached_result = evidence_cache[cve_id]
                    sources = cached_result.get("sources", [])

                    if not sources:
                        result = {
                            "claim": claim_text,
                            "verdict": "inconclusive",
                            "confidence": "low",
                            "explanation": "No reusable evidence was available.",
                            "evidence": [],
                            "sources": []
                        }
                    else:
                        from analysis.claim_verifier import retrieve_webpage

                        evidence = []

                        for source in sources:
                            page = retrieve_webpage(source["url"])

                            if page and page.get("retrieval_status") == "success":
                                evidence.append({
                                    "title": page["title"],
                                    "url": page["url"],
                                    "text": page["text"]
                                })

                        if evidence:
                            assessment = ask_ollama(claim_text, evidence)

                            if len(evidence) < 2 and assessment.get("confidence") == "high":
                                assessment["confidence"] = "medium"

                            for source in evidence:
                                if "Vulnerability status: Awaiting Analysis" in source["text"]:
                                    assessment["confidence"] = "medium"
                                    assessment["explanation"] += (
                                        " NVD status is Awaiting Analysis; "
                                        "independent corroboration is recommended."
                                    )

                            result = {
                                "claim": claim_text,
                                **assessment,
                                "sources": [
                                    {
                                        "title": source["title"],
                                        "url": source["url"]
                                    }
                                    for source in evidence
                                ]
                            }
                        else:
                            result = {
                                "claim": claim_text,
                                "verdict": "inconclusive",
                                "confidence": "low",
                                "explanation": "Cached source could not be retrieved.",
                                "evidence": [],
                                "sources": sources
                            }

                verification_results.append({
                    "platform": post.get("platform"),
                    "content_id": post.get("content_id"),
                    "author": post.get("author"),
                    "published_at": post.get("published_at"),
                    "post_url": post.get("post_url"),
                    "cve_id": cve_id,
                    "claim_type": claim_data.get("claim_type"),
                    "verification": result
                })

            except Exception as error:
                print(f"Verification error: {error}")

                verification_results.append({
                    "platform": post.get("platform"),
                    "content_id": post.get("content_id"),
                    "author": post.get("author"),
                    "post_url": post.get("post_url"),
                    "cve_id": cve_id,
                    "claim": claim_text,
                    "verification": {
                        "verdict": "inconclusive",
                        "confidence": "low",
                        "explanation": str(error),
                        "sources": []
                    }
                })

    counts = {
        "total_cve_claims": len(verification_results),
        "unique_cves": len(evidence_cache),
        "supported": 0,
        "contradicted": 0,
        "inconclusive": 0,
        "not_applicable": 0
    }

    for item in verification_results:
        verdict = item["verification"].get("verdict", "inconclusive")

        if verdict not in counts:
            verdict = "inconclusive"

        counts[verdict] += 1

    report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "Evidence-Based Claim Verification",
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "verification_method": "NVD API and Ollama",
        "statistics": counts,
        "limitations": [
            "Only claims containing CVE identifiers are processed.",
            "NVD record retrieval does not independently prove every claim detail.",
            "Claims are assessed individually against retrieved NVD evidence.",
            "NVD status and source attribution must be considered.",
            "Non-CVE claims remain unverified by this module.",
            "AI-generated assessments require analyst review."
        ],
        "verification_results": verification_results
    }

    save_report(
        report,
        "claim_verification_report",
        output_dir=output_dir
    )

    print("\nCLAIM VERIFICATION SUMMARY")
    print("=" * 45)

    for key, value in counts.items():
        print(f"{key}: {value}")

    return report


def create_combined_report(
    narrative_report,
    coordination_report,
    misinformation_report,
    verification_report,
    output_dir=None
):
    print("\nCombining analysis reports...")



    combined_report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "Combined Intelligence Analysis",
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),

        "source_file": narrative_report.get("source_file"),

        "executive_summary": {
            "posts_analyzed": narrative_report["statistics"]["analyzed_posts"],
            "narrative_clusters": narrative_report["statistics"]["narrative_clusters"],
            "individual_posts": narrative_report["statistics"]["individual_posts"],
            "unique_accounts": coordination_report["account_coverage"]["unique_accounts"],
            "similar_content_pairs": coordination_report["statistics"]["similar_content_pairs"],
            "shared_urls": coordination_report["statistics"]["shared_urls"],
            "potential_coordination_groups": coordination_report["statistics"]["potential_coordination_groups"],
            "claims_extracted": misinformation_report["statistics"]["total_claims_extracted"],
            "posts_with_extraction_failures": misinformation_report["statistics"]["failed_posts"],
            "cve_claims_verified": verification_report["statistics"]["total_cve_claims"],
            "unique_cves_checked": verification_report["statistics"]["unique_cves"],
            "supported_claims": verification_report["statistics"]["supported"],
            "contradicted_claims": verification_report["statistics"]["contradicted"],
            "inconclusive_claims": verification_report["statistics"]["inconclusive"]
        },

        "narrative_analysis": narrative_report,
        "coordinated_activity_analysis": coordination_report,
        "misinformation_claim_extraction": misinformation_report,
        "claim_verification": verification_report
    }

    save_report(
        combined_report,
        "combined_report",
        output_dir=output_dir
    )

    print("\nCOMBINED ANALYSIS COMPLETED")
    print("=" * 45)

    for key, value in combined_report["executive_summary"].items():
        print(f"{key}: {value}")

    return combined_report

def main():
    print("=" * 55)
    print("SOCMINT COORDINATED ACTIVITY DETECTOR")
    print("=" * 55)

    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

    print("\n[1/4] Running narrative detection...")
    narrative_report = run_narrative_detection()

    print("\n[2/4] Running coordinated activity detection...")
    coordination_report = run_coordination_detection()

    print("\n[3/4] Loading claim extraction and verifying CVE claims...")
    misinformation_report = load_latest_report(
        "misinformation_report_*.json"
    )

    verification_report = run_claim_verification(
        misinformation_report
    )

    print("\n[4/4] Creating combined intelligence report...")

    create_combined_report(
        narrative_report,
        coordination_report,
        misinformation_report,
        verification_report
    )


if __name__ == "__main__":
    main()
