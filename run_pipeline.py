
import asyncio
from datetime import datetime, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
RUNS_DIR = BASE_DIR / "data" / "runs"


def format_date(value):
    """Accept date objects or YYYY-MM-DD strings."""
    if hasattr(value, "isoformat"):
        return value.isoformat()

    return str(value)


def latest_report(directory, prefix):
    """Find the newest report with the requested prefix."""
    files = list(directory.glob(f"{prefix}_*.json"))

    if not files:
        raise FileNotFoundError(
            f"No {prefix} report found in {directory}"
        )

    return max(files, key=lambda item: item.stat().st_mtime)


def run_pipeline(
    topic,
    start_date,
    end_date,
    platforms,
    telegram_channels=None,
    telegram_limit=5000,
    youtube_limit=20,
    comments_per_video=20
):
    """Collect and analyze one independent SOCMINT search."""

    if not topic or not topic.strip():
        raise ValueError("A search keyword is required.")

    start_date = format_date(start_date)
    end_date = format_date(end_date)

    if end_date < start_date:
        raise ValueError("End date cannot be earlier than start date.")

    selected = {
        str(platform).strip().lower()
        for platform in platforms
    }

    if not selected or not selected.issubset({"telegram", "youtube"}):
        raise ValueError("Select Telegram, YouTube, or both.")

    if "telegram" in selected and not telegram_channels:
        raise ValueError("Telegram channel usernames are required.")

    # Create a unique folder for this search.
    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    run_dir = RUNS_DIR / run_id
    raw_dir = run_dir / "raw"
    processed_dir = run_dir / "processed"
    analysis_dir = run_dir / "analysis"

    for directory in [raw_dir, processed_dir, analysis_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    collection_files = []
    collection_results = {}

    # ----------------------------------------
    # 1. COLLECT TELEGRAM DATA
    # ----------------------------------------

    if "telegram" in selected:
        from collectors.telegram_collector import main as collect_telegram

        output_path, result = asyncio.run(
            collect_telegram(
                keyword_input=topic,
                channels_input=(
                    ",".join(telegram_channels)
                    if isinstance(telegram_channels, (list, tuple))
                    else telegram_channels
                ),
                start_input=start_date,
                end_input=end_date,
                limit_input=str(telegram_limit),
                output_dir=raw_dir
            )
        )

        if not output_path:
            raise RuntimeError("Telegram collection did not produce an output file.")

        collection_files.append(Path(output_path))
        collection_results["telegram"] = result

    # ----------------------------------------
    # 2. COLLECT YOUTUBE DATA
    # ----------------------------------------

    if "youtube" in selected:
        from collectors.youtube_collector import main as collect_youtube

        output_path, result = collect_youtube(
            keyword=topic,
            start_input=start_date,
            end_input=end_date,
            max_input=str(youtube_limit),
            comments_input=str(comments_per_video),
            output_dir=raw_dir
        )

        if not output_path:
            raise RuntimeError("YouTube collection did not produce an output file.")

        collection_files.append(Path(output_path))
        collection_results["youtube"] = result

    # ----------------------------------------
    # 3. NORMALIZE CURRENT SEARCH FILES
    # ----------------------------------------

    from processors.data_normalizer import main as normalize_data

    dataset_path, normalization_statistics = normalize_data(
        input_files=collection_files,
        output_dir=processed_dir
    )

    if not dataset_path:
        raise RuntimeError("Data normalization produced no dataset.")

    # ----------------------------------------
    # 4. NARRATIVE DETECTION
    # ----------------------------------------

    from analysis.narrative_detector import main as run_narratives

    narrative_report = run_narratives(
        dataset_path=dataset_path,
        output_dir=analysis_dir
    )

    if not narrative_report:
        raise RuntimeError("Narrative analysis produced no report.")

    # ----------------------------------------
    # 5. COORDINATED ACTIVITY DETECTION
    # ----------------------------------------

    from analysis.coordinated_activity_detector import main as run_coordination

    coordination_report = run_coordination(
        dataset_path=dataset_path,
        output_dir=analysis_dir
    )

    if not coordination_report:
        raise RuntimeError("Coordination analysis produced no report.")

    # ----------------------------------------
    # 6. AI-ASSISTED CLAIM EXTRACTION
    # ----------------------------------------

    from analysis.misinformation_detector import main as run_claim_extraction

    misinformation_report = run_claim_extraction(
        dataset_path=dataset_path,
        output_dir=analysis_dir
    )

    if not misinformation_report:
        raise RuntimeError("Claim extraction produced no report.")

    # ----------------------------------------
    # 7. CLAIM VERIFICATION AND COMBINED REPORT
    # ----------------------------------------

    from app import (
        run_claim_verification,
        create_combined_report
    )

    verification_report = run_claim_verification(
        misinformation_report,
        output_dir=analysis_dir
    )

    combined_report = create_combined_report(
        narrative_report,
        coordination_report,
        misinformation_report,
        verification_report,
        output_dir=analysis_dir
    )

    # ----------------------------------------
    # 8. RETURN RESULTS TO DASHBOARD
    # ----------------------------------------

    report_paths = {
        "narrative": latest_report(analysis_dir, "narrative_report"),
        "coordination": latest_report(analysis_dir, "coordination_report"),
        "misinformation": latest_report(analysis_dir, "misinformation_report"),
        "verification": latest_report(analysis_dir, "claim_verification_report"),
        "combined": latest_report(analysis_dir, "combined_report")
    }

    return {
        "run_id": run_id,
        "run_directory": run_dir,
        "dataset_path": Path(dataset_path),
        "collection_files": collection_files,
        "collection_results": collection_results,
        "normalization_statistics": normalization_statistics,
        "reports": report_paths,
        "combined_report": combined_report
    }
