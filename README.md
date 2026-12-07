# SOCMINT Coordinated Activity Detector

A Python-based Social Media Intelligence (SOCMINT) prototype for collecting public social media data, identifying related narratives, detecting potential coordinated activity, and extracting factual claims for evidence-based assessment.

## Project Overview

This project demonstrates an automated workflow for analyzing public information from Telegram and YouTube.

It combines platform data collection, data normalization, text similarity analysis, account coordination indicators, AI-assisted claim extraction, evidence retrieval, and interactive reporting.

The objective is to help analysts identify patterns that may warrant further investigation. The system does not independently determine whether an account is malicious or whether a post is misinformation.

## Implemented Features

### 1. Social Media Data Collection

- **Telegram:** Collects public channel messages using keywords and a specified date range.
- **YouTube:** Searches videos using keywords and a specified date range, collecting metadata, engagement statistics, and available comments.
- Exports collected records into JSON files.

### 2. Data Normalization

- Converts Telegram and YouTube records into a unified structure.
- Standardizes timestamps to UTC.
- Removes duplicate records.
- Tracks missing fields and processing errors.

### 3. Narrative Detection

- Generates multilingual text embeddings using `paraphrase-multilingual-MiniLM-L12-v2`.
- Uses cosine similarity and DBSCAN clustering to identify semantically related posts.
- Extracts representative keywords using TF-IDF.
- Provides narrative volume over time and platform distribution.
- Includes earliest-observed-post information and platform spread analysis where narrative clusters are identified.

### 4. Coordinated Activity Detection

- Compares post text using character and token similarity.
- Identifies similar posts published within a 60-minute window.
- Checks for external URLs shared by multiple accounts.
- Groups accounts based on observed connections and produces supporting evidence.

### 5. AI-Assisted Claim Extraction

- Uses the local Ollama model `qwen3.5:4b`.
- Extracts distinct factual claims from collected posts.
- Identifies entities and classifies claims into categories such as incidents, vulnerabilities, malware, data breaches, statistics, and attribution.
- Validates returned JSON structures and retries failed extraction requests.

### 6. Evidence-Based Claim Verification

- Identifies claims containing CVE identifiers.
- Retrieves corresponding vulnerability records through the National Vulnerability Database (NVD) API.
- Uses Ollama to compare extracted claims against retrieved evidence.
- Produces one of four assessment labels: `supported`, `contradicted`, `inconclusive`, or `not_applicable`.
- Includes evidence references and confidence assessments.
- Applies conservative safeguards to downgrade certain partially supported claims.

**Important:** Claim extraction is not fact-checking. The verification module currently focuses on CVE-related claims and NVD evidence. Other claim types are not comprehensively verified. Automated safeguards are limited and do not replace human review.

### 7. Interactive Dashboard

The Streamlit dashboard provides a visual interface for reviewing generated analysis reports.

It includes:

- Overview metrics and platform distribution.
- Daily post volume.
- Narrative analysis results.
- Coordinated activity findings.
- CVE claim verification results and supporting evidence.
- Collected post records.
- JSON report downloads and CSV export.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Telegram collection | Telethon |
| YouTube collection | YouTube Data API v3 |
| Data processing | Python, JSON |
| Text embeddings | Sentence Transformers |
| Narrative clustering | Scikit-learn DBSCAN |
| Keyword extraction | TF-IDF |
| Coordination analysis | SequenceMatcher, token similarity, NetworkX |
| AI-assisted analysis | Ollama, Qwen 3.5 4B |
| Vulnerability evidence | NVD API |
| Dashboard | Streamlit |
| Testing | Python unittest |

## Project Structure

```text
SOCMINT-Coordinated-Activity-Detector/
│
├── analysis/
│   ├── narrative_detector.py
│   ├── coordinated_activity_detector.py
│   ├── misinformation_detector.py
│   ├── claim_verifier.py
│   └── test_ollama.py
│
├── collectors/
│   ├── telegram_collector.py
│   ├── youtube_collector.py
│   └── test_telegram_channel.py
│
├── processors/
│   └── data_normalizer.py
│
├── tests/
│   ├── __init__.py
│   ├── test_coordinated_activity.py
│   └── test_narrative_pipeline.py
│
├── data/
│   ├── raw/
│   └── processed/
│       └── analysis/
│
├── app.py
├── dashboard.py
├── config.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Requirements

- Python 3.10 or later
- Telegram API credentials
- YouTube Data API v3 key
- Ollama installed locally
- Qwen 3.5 4B model downloaded through Ollama
- Internet connection for platform APIs and NVD evidence retrieval

## Installation

Clone the repository:

```bash
git clone https://github.com/Xti4NG0LD/SOCMINT-Coordinated-Activity-Detector.git
cd SOCMINT-Coordinated-Activity-Detector
```

Create and activate a virtual environment.

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root directory.

Add the required credentials:

```env
TELEGRAM_API_ID=your_telegram_api_id
TELEGRAM_API_HASH=your_telegram_api_hash
YOUTUBE_API_KEY=your_youtube_api_key
```

Obtain Telegram API credentials from:

https://my.telegram.org

Create a YouTube Data API v3 key through Google Cloud Console:

https://console.cloud.google.com/

Do not commit your `.env` file or Telegram session files to GitHub.

## Ollama Setup

Install Ollama and download the required model:

```powershell
ollama pull qwen3.5:4b
```

Make sure Ollama is running locally before executing the AI-assisted modules.

The application uses the local Ollama API at:

```text
http://localhost:11434/api/chat
```

## Usage

### 1. Collect Data

Run the collectors separately.

**Telegram collector:**

```powershell
python collectors/telegram_collector.py
```

Enter the keywords, public channel usernames, date range, and maximum number of messages to scan.

**YouTube collector:**

```powershell
python collectors/youtube_collector.py
```

Enter the search keyword, date range, maximum number of videos, and maximum comments per video.

Collected JSON files are saved in:

```text
data/raw/
```

### 2. Normalize Data

```powershell
python processors/data_normalizer.py
```

The unified dataset is saved in:

```text
data/processed/
```

### 3. Extract Factual Claims

```powershell
python analysis/misinformation_detector.py
```

This uses the local Ollama model to extract factual claims from collected posts.

### 4. Run the Analysis Pipeline

```powershell
python app.py
```

The pipeline performs:

1. Narrative detection.
2. Coordinated activity detection.
3. CVE claim verification.
4. Combined intelligence report generation.

It expects a previously generated claim-extraction report.

Analysis reports are saved in:

```text
data/processed/analysis/
```

### 5. Launch the Dashboard

```powershell
streamlit run dashboard.py
```

The dashboard reads the generated analysis reports and provides an interactive interface for reviewing the results.

Run the analysis pipeline before launching the dashboard to ensure that the latest reports are available.

## Running Tests

Run the automated test suite:

```powershell
python -m unittest discover -s tests -t . -v
```

The project includes nine automated tests covering narrative grouping, unrelated post separation, account grouping, text similarity, time-window constraints, and shared URL evidence.

## Current Prototype Results

The sample dataset contained:

| Metric | Result |
|---|---:|
| Total posts | 19 |
| Telegram posts | 3 |
| YouTube posts | 16 |
| Unique platform account identifiers | 17 |
| Narrative clusters | 0 |
| Unclustered posts | 19 |
| Similar content pairs | 0 |
| Shared URLs detected | 0 |
| Potential coordination groups | 0 |
| Factual claims extracted | 77 |
| Posts with extraction failures | 2 |
| CVE-related claims assessed | 8 |
| Unique CVE identifiers checked | 2 |
| Supported assessments | 0 |
| Contradicted assessments | 0 |
| Inconclusive assessments | 8 |

The analysis identified no narrative clusters or potential coordination groups in this sample.

All eight CVE-related claim assessments were classified as inconclusive because the retrieved evidence did not sufficiently establish all material details.

These results describe the tested dataset only. They do not establish that coordinated activity or misinformation was absent.

## Limitations

- Collection currently supports Telegram and YouTube only.
- Collection coverage depends on API access, available public content, search behavior, date limits, and platform restrictions.
- Similarity-based coordination indicators may produce false positives and false negatives.
- Account creation dates, profile image reuse, and broader amplification-network analysis are not currently implemented.
- Accounts are not verified as real individuals or attributed to an organization.
- AI-generated claims and assessments require human review.
- NVD evidence alone cannot verify every detail of a vulnerability-related claim.
- Non-CVE claims are not comprehensively verified.
- The prototype has not been validated against a large, labeled benchmark dataset.

## Responsible Use

This project is intended for research, defensive intelligence analysis, and educational purposes.

Only collect information that you are authorized to access. Respect platform terms, privacy requirements, API limitations, and applicable laws.

Potential coordination findings and claim assessments should be treated as investigative leads, not definitive conclusions.

## Author

Developed as a technical assessment project demonstrating Python automation, SOCMINT collection, narrative analysis, coordinated activity detection, AI-assisted claim extraction, and evidence-based claim assessment.
