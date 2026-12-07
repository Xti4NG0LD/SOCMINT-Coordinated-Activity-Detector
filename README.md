# SOCMINT Coordinated Activity Detector

A Python-based Social Media Intelligence (SOCMINT) prototype for
collecting public social media data, identifying related narratives,
detecting potential coordinated activity, and extracting factual claims
for evidence-based assessment.

## Project Overview

This project demonstrates an automated workflow for analyzing public
information from Telegram and YouTube.

It combines platform data collection, data normalization, narrative
analysis, coordination indicators, AI-assisted claim extraction, limited
evidence retrieval, and interactive reporting. The objective is to help
analysts identify patterns that may warrant further investigation. The
system does not independently determine whether an account is malicious
or whether a post is misinformation.

## Implemented Features

### 1. Social Media Data Collection

-   **Telegram:** Collects public channel messages using keywords and a
    specified date range.
-   **YouTube:** Searches videos using keywords and a specified date
    range, collecting metadata, engagement statistics, and available
    comments.
-   Exports collected records into JSON files.

### 2. Data Normalization

-   Converts Telegram and YouTube records into a unified structure.
-   Standardizes timestamps to UTC.
-   Removes duplicate records.
-   Tracks missing fields and processing errors.

### 3. Narrative Detection

-   Generates multilingual text embeddings using
    `paraphrase-multilingual-MiniLM-L12-v2`.
-   Uses cosine similarity and DBSCAN clustering to identify
    semantically related posts.
-   Extracts representative keywords using TF-IDF.
-   Reports narrative volume over time and platform distribution where
    clusters are found.

### 4. Coordinated Activity Detection

-   Compares post text using character and token similarity.
-   Identifies similar posts published within a 60-minute window.
-   Checks for external URLs shared by multiple accounts.
-   Groups accounts based on observed connections and provides
    supporting evidence.

### 5. AI-Assisted Claim Extraction

-   Uses the locally hosted Ollama model `qwen3.5:4b`.
-   Extracts distinct factual claims from collected posts.
-   Classifies claims into categories such as incidents,
    vulnerabilities, malware, data breaches, statistics, and
    attribution.
-   Validates returned JSON structures and retries failed extraction
    requests.

### 6. Evidence-Based Claim Verification

-   Identifies claims containing CVE identifiers.
-   Retrieves corresponding vulnerability records through the National
    Vulnerability Database (NVD) API.
-   Uses Ollama to compare extracted claims against retrieved evidence.
-   Produces one of four assessment labels: `supported`, `contradicted`,
    `inconclusive`, or `not_applicable`.

**Important:** Claim extraction is not fact-checking. The verification
module currently focuses on CVE-related claims and NVD evidence. Other
claim types are not comprehensively verified. Automated assessments
require human review.

### 7. Interactive Dashboard and Pipeline

The Streamlit dashboard provides an interface to start a collection and
analysis run and review its outputs.

The integrated workflow accepts: - A topic or search keyword. - A start
and end date. - Telegram and/or YouTube as selected platforms. - Public
Telegram channel usernames when Telegram is selected.

The pipeline collects data, normalizes records, runs narrative and
coordination analysis, extracts claims, performs the current CVE-focused
verification step, and generates combined reports. Each run is stored
separately under `data/runs/`.

The dashboard includes: - Overview metrics and platform distribution. -
Daily post volume. - Narrative analysis results. - Coordinated activity
findings. - Claim extraction and CVE verification results. - Collected
post records. - JSON report downloads and CSV export.

## Technology Stack

  Component                Technology
  ------------------------ ---------------------------------------------
  Programming language     Python
  Telegram collection      Telethon
  YouTube collection       YouTube Data API v3
  Data processing          Python, JSON
  Text embeddings          Sentence Transformers
  Narrative clustering     Scikit-learn DBSCAN
  Keyword extraction       TF-IDF
  Coordination analysis    SequenceMatcher, token similarity, NetworkX
  AI-assisted analysis     Ollama, Qwen 3.5 4B
  Vulnerability evidence   NVD API
  Dashboard                Streamlit
  Testing                  Python unittest

## Project Structure

``` text
SOCMINT-Coordinated-Activity-Detector/
├── analysis/
│   ├── narrative_detector.py
│   ├── coordinated_activity_detector.py
│   ├── misinformation_detector.py
│   ├── claim_verifier.py
│   └── test_ollama.py
├── collectors/
│   ├── telegram_collector.py
│   ├── youtube_collector.py
│   └── test_telegram_channel.py
├── processors/
│   └── data_normalizer.py
├── tests/
│   ├── __init__.py
│   ├── test_coordinated_activity.py
│   └── test_narrative_pipeline.py
├── data/
│   └── runs/                 # Generated per-run data; ignored by Git
├── app.py
├── dashboard.py
├── run_pipeline.py
├── config.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Requirements

-   Python 3.10 or later
-   Telegram API credentials if using Telegram collection
-   YouTube Data API v3 key if using YouTube collection
-   Ollama installed locally
-   Qwen 3.5 4B model downloaded through Ollama
-   Internet connection for platform APIs and NVD evidence retrieval

## Installation

Clone the repository:

``` powershell
git clone https://github.com/Xti4NG0LD/SOCMINT-Coordinated-Activity-Detector.git
cd SOCMINT-Coordinated-Activity-Detector
```

Create and activate a virtual environment:

``` powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

``` powershell
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root directory.

Add the credentials for the platforms you intend to use:

``` env
TELEGRAM_API_ID=your_telegram_api_id
TELEGRAM_API_HASH=your_telegram_api_hash
YOUTUBE_API_KEY=your_youtube_api_key
```

Obtain Telegram API credentials from
[my.telegram.org](https://my.telegram.org).

Create a YouTube Data API v3 key through the [Google Cloud
Console](https://console.cloud.google.com/).

Do not commit your `.env` file or Telegram session files to GitHub. Only
configure credentials for platforms you plan to use.

## Ollama Setup

Install Ollama and download the required model:

``` powershell
ollama pull qwen3.5:4b
```

Make sure Ollama is running locally before starting the analysis
workflow. The application uses the local Ollama API at:

``` text
http://localhost:11434/api/chat
```

## Run the Integrated Dashboard

From the project root, with the virtual environment activated:

``` powershell
streamlit run dashboard.py
```

In the dashboard:

1.  Enter a topic or keyword to investigate.
2.  Select the start and end dates.
3.  Select Telegram, YouTube, or both.
4.  If Telegram is selected, enter the public channel usernames to
    search.
5.  Start the run and wait for collection and analysis to finish.
6.  Review the overview, narrative, coordination, claim, and post
    results.

A run creates its own folder under:

``` text
data/runs/<run_id>/
```

The folder contains raw collection output, the normalized dataset, and
generated analysis reports. These run artifacts are excluded from Git by
`.gitignore`.

**Platform note:** Telegram collection requires valid Telegram API
credentials and public channel usernames. YouTube collection requires a
valid YouTube Data API key. Collection results depend on API access,
platform restrictions, search behavior, and available public content.

## Run Individual Modules

The modules can also be run separately for development or
troubleshooting. For example:

``` powershell
python collectors/youtube_collector.py
python processors/data_normalizer.py
python analysis/narrative_detector.py
python analysis/coordinated_activity_detector.py
python analysis/misinformation_detector.py
```

The integrated dashboard workflow is the recommended demonstration path.

## Running Tests

Run the automated test suite:

``` powershell
python -m unittest discover -s tests -t . -v
```

The current test suite contains nine automated tests covering narrative
grouping, unrelated-post separation, account grouping, text similarity,
time-window constraints, shared URL evidence, and confidence assessment.

## Sample Demonstration Results

A sample run performed on 7 December 2026 used the topic
`cybersecurity`, the date range 1--7 December 2026, and YouTube
collection. The run produced the following results:

  Metric                                             Result
  ------------------------------------------------ --------
  Posts collected                                        20
  Unique accounts                                        19
  Narrative clusters                                      2
  Potential coordination groups                           0
  Factual claims extracted                               37
  Posts with claim-extraction failures                    1
  CVE-related claims identified for verification          0

No CVE-related claims were identified in this sample. The general
factual claims extracted from posts were therefore not assessed by the
CVE-focused verification module.

These results describe this sample only. Zero detected coordination
groups does not prove that coordination was absent. A small sample may
not contain enough evidence to trigger the implemented detection rules.

## Limitations

-   Collection currently supports Telegram and YouTube only.
-   Collection coverage depends on API access, available public content,
    search behavior, date limits, and platform restrictions.
-   Similarity-based coordination indicators may produce false positives
    and false negatives.
-   Account creation dates, profile image reuse, and broader
    amplification-network analysis are not currently implemented.
-   The system does not establish account ownership, malicious intent,
    or organizational attribution.
-   AI-generated claims and assessments may be incomplete or inaccurate
    and require human review.
-   NVD evidence alone cannot verify every detail of a
    vulnerability-related claim.
-   Non-CVE claims are not comprehensively verified.
-   The prototype has not been validated against a large, labeled
    benchmark dataset; precision and recall have not been established.

## Responsible Use

This project is intended for research, defensive intelligence analysis,
and educational purposes.

Only collect information that you are authorized to access. Respect
platform terms, privacy requirements, API limitations, and applicable
laws.

Potential coordination findings and claim assessments should be treated
as investigative leads, not definitive conclusions. Human analysts
remain responsible for evaluating context and making final judgments.

## Author

Developed as a technical assessment project demonstrating Python
automation, SOCMINT collection, narrative analysis, coordinated activity
detection, AI-assisted claim extraction, and evidence-based claim
assessment.
