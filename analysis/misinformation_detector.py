
import json
import urllib.request
import urllib.error

from pathlib import Path
from datetime import datetime, timezone


# Configuration
MODEL = "qwen3.5:4b"
OLLAMA_URL = "http://localhost:11434/api/chat"

DATA_DIR = Path("data/processed")
OUTPUT_DIR = DATA_DIR / "analysis"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_latest_dataset():
    """Load the latest unified dataset."""

    files = list(DATA_DIR.glob("unified_dataset_*.json"))

    if not files:
        raise FileNotFoundError("No unified dataset found.")

    latest_file = max(files, key=lambda file: file.stat().st_mtime)

    with open(latest_file, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    print(f"Loaded dataset: {latest_file.name}")

    return dataset, latest_file.name



def extract_claims_with_ollama(post_text):
    """Use Ollama to extract factual claims with retry handling."""

    prompt = f"""
You are assisting with open-source information analysis.

Extract distinct factual claims from this social media post.

Rules:
- Extract only factual statements that can potentially be verified.
- Combine closely related facts.
- Avoid duplicate claims.
- Preserve dates, numbers, names, versions, and technical details.
- Exclude opinions, questions, advice, and promotional language.
- Do not determine whether claims are true or false.
- Do not invent information.
- Return only necessary distinct claims, maximum 10.
- If no factual claims exist, return an empty claims array.

Return valid JSON in this exact structure:
{{
    "claims": [
        {{
            "claim_text": "The factual claim",
            "entities": ["Entity 1"],
            "claim_type": "incident"
        }}
    ]
}}

Allowed claim_type values:
incident, vulnerability, malware, data_breach, statistic, attribution, other

SOCIAL MEDIA POST:
{post_text}
"""

    for attempt in range(1, 3):
        try:
            payload = {
                "model": MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0.1,
                    "num_ctx": 8192
                }
            }

            request = urllib.request.Request(
                OLLAMA_URL,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )

            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.loads(response.read().decode("utf-8"))

            content = result.get("message", {}).get("content", "").strip()

            if not content:
                raise ValueError("Ollama returned an empty response.")

            ai_output = json.loads(content)

            if not isinstance(ai_output, dict):
                raise ValueError("AI response must be a JSON object.")

            claims = ai_output.get("claims")

            if not isinstance(claims, list):
                raise ValueError("Invalid AI response: claims must be a list.")

            validated_claims = []

            for claim in claims:
                if not isinstance(claim, dict):
                    continue

                claim_text = claim.get("claim_text")
                entities = claim.get("entities", [])
                claim_type = claim.get("claim_type", "other")

                if not isinstance(claim_text, str) or not claim_text.strip():
                    continue

                if not isinstance(entities, list):
                    entities = []

                if claim_type not in [
                    "incident", "vulnerability", "malware",
                    "data_breach", "statistic", "attribution", "other"
                ]:
                    claim_type = "other"

                validated_claims.append({
                    "claim_text": claim_text.strip(),
                    "entities": entities,
                    "claim_type": claim_type
                })

            return validated_claims

        except (
            json.JSONDecodeError,
            ValueError,
            KeyError,
            urllib.error.URLError,
            TimeoutError
        ) as error:

            print(f"Attempt {attempt}/2 failed: {error}")

            if attempt == 2:
                raise

    return []



def analyze_posts(posts):
    """Extract claims while preserving original post information."""

    results = []
    failed_posts = []

    for index, post in enumerate(posts, start=1):

        text = post.get("text") or post.get("title") or ""

        print(f"\nAnalyzing post {index}/{len(posts)}...")

        if not text.strip():
            print("Skipped: No text available.")
            continue
        if str(post.get("content_id")) == "359":
            print(f"\nDEBUG - Post 359 text length: {len(text)} characters")
        try:
            claims = extract_claims_with_ollama(text)

            results.append({
                "platform": post.get("platform"),
                "content_id": post.get("content_id"),
                "author": post.get("author"),
                "published_at": post.get("published_at"),
                "post_url": post.get("url"),
                "extracted_claims": claims,
                "claim_count": len(claims),
                "analysis_status": "completed"
            })

            print(f"Claims extracted: {len(claims)}")

        except (urllib.error.URLError, TimeoutError, ValueError,
                KeyError, json.JSONDecodeError) as error:

            print(f"Analysis failed: {error}")

            failed_posts.append({
                "content_id": post.get("content_id"),
                "platform": post.get("platform"),
                "error": str(error)
            })

    return results, failed_posts


def main(dataset_path=None, output_dir=None):

    print("=" * 55)
    print("AI-ASSISTED CLAIM EXTRACTION")
    print("=" * 55)

    if dataset_path is None:
        dataset, source_file = load_latest_dataset()
    else:
        dataset_path = Path(dataset_path)

        with open(dataset_path, "r", encoding="utf-8") as file:
            dataset = json.load(file)

        source_file = dataset_path.name

    posts = dataset.get("posts", [])

    if not posts:
        raise ValueError("The unified dataset contains no posts.")

    print(f"Total posts to analyze: {len(posts)}")
    print(f"AI model: {MODEL}")

    results, failed_posts = analyze_posts(posts)

    total_claims = sum(
        result["claim_count"] for result in results
    )

    report = {
        "project": "SOCMINT Coordinated Activity Detector",
        "module": "AI-Assisted Claim Extraction",
        "source_file": source_file,
        "model": MODEL,
        "analysis_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "statistics": {
            "total_posts": len(posts),
            "successfully_analyzed": len(results),
            "failed_posts": len(failed_posts),
            "total_claims_extracted": total_claims
        },

        "claim_extraction_results": results,
        "failed_posts": failed_posts,

        "limitations": [
            "AI-extracted claims require human review.",
            "Claim extraction does not establish factual accuracy.",
            "The model may omit claims or extract inaccurate summaries.",
            "Claims may lose context when separated from their original posts.",
            "Multilingual content may require additional language validation.",
            "No external source verification is performed in this module."
        ]
    }

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    run_output_dir = (
        Path(output_dir)
        if output_dir is not None
        else OUTPUT_DIR
    )

    run_output_dir.mkdir(parents=True, exist_ok=True)

    output_file = run_output_dir / f"misinformation_report_{timestamp}.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 55)
    print("CLAIM EXTRACTION COMPLETED")
    print("=" * 55)

    print(f"Posts analyzed: {len(results)}")
    print(f"Failed posts: {len(failed_posts)}")
    print(f"Claims extracted: {total_claims}")
    print(f"\nJSON report: {output_file.resolve()}")

    return report

if __name__ == "__main__":
    main()
