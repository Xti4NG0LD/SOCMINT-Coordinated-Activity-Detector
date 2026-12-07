# Technical Assessment Report

## SOCMINT Coordinated Activity and Misinformation Analysis

**Project:** SOCMINT Coordinated Activity Detector\
**Purpose:** Technical Assessment -- Threat Intelligence Analyst\
**Sample run date:** 7 December 2026

------------------------------------------------------------------------

## 1. Executive Summary

This project implements a Python-based Social Media Intelligence
(SOCMINT) prototype designed to collect and analyze publicly available
information from Telegram and YouTube.

The system combines automated data collection, data normalization,
narrative detection, coordinated activity analysis, AI-assisted factual
claim extraction, and evidence-based assessment of selected
vulnerability-related claims. An integrated Streamlit dashboard provides
a user interface for initiating collection and analysis runs and
reviewing generated reports.

A sample run on 7 December 2026 used the topic `cybersecurity`, the date
range 1--7 December 2026, and YouTube collection. It collected 20 posts
from 19 unique accounts and produced two narrative clusters. The
coordination detector identified no groups meeting its current evidence
rules. The claim extraction module extracted 37 factual claims; one post
encountered an extraction failure. No CVE-related claims were
identified, so the CVE-focused verification module had no claims to
assess.

These results demonstrate the workflow and its current capabilities.
They do not establish the absence or presence of misinformation or
coordinated campaigns.

## 2. Objectives

The primary objectives were to:

1.  Automate the collection of public social media information.
2.  Normalize records from different platforms into a unified dataset.
3.  Identify groups of posts discussing potentially related narratives.
4.  Detect accounts exhibiting similar posting behavior.
5.  Extract factual claims from social media content.
6.  Compare selected claims against external evidence.
7.  Generate structured reports and an interactive interface for analyst
    review.

## 3. System Architecture

The system follows a modular processing workflow:

1.  Collect public platform data.
2.  Normalize platform-specific records.
3.  Detect semantically related narratives.
4.  Identify potential coordination indicators.
5.  Extract factual claims using a locally hosted language model.
6.  Assess CVE-related claims against NVD evidence.
7.  Generate reports for review in the Streamlit dashboard.

### 3.1 Data Collection

Two platform collectors were implemented:

-   **Telegram:** Uses Telethon to collect messages from specified
    public channels.
-   **YouTube:** Uses YouTube Data API v3 to search for relevant videos
    and retrieve available metadata, engagement statistics, and
    comments.

The collectors accept topic-related keywords and date ranges. Collection
coverage depends on API access, search behavior, public availability,
and platform restrictions.

### 3.2 Data Normalization

The data normalizer converts platform-specific records into a common
structure. Its responsibilities include:

-   Standardizing timestamps to UTC.
-   Mapping platform-specific fields.
-   Removing duplicate records.
-   Recording missing fields and processing errors.

### 3.3 Narrative Detection

The narrative detector uses multilingual sentence embeddings generated
by `paraphrase-multilingual-MiniLM-L12-v2`.

Cosine similarity is calculated between posts, and DBSCAN is used to
group semantically related content.

The configured clustering parameters are:

-   Epsilon (`eps`): 0.35
-   Minimum samples: 2

TF-IDF is used to extract representative keywords. Additional
shared-term and keyword filtering heuristics are used to improve the
interpretability of cluster labels.

Narrative clusters are analytical groupings, not proof that posts refer
to the same real-world event. The output should be reviewed in context.

### 3.4 Coordinated Activity Detection

The coordination detector compares posts from different accounts using:

-   Character similarity through Python's `SequenceMatcher`.
-   Token similarity using Jaccard similarity.
-   A maximum publication-time difference of 60 minutes.
-   Shared external URL evidence.

Current thresholds:

  Indicator                                     Threshold
  ----------------------------- -------------------------
  Character similarity                               0.85
  Token similarity                                   0.80
  Time window                                  60 minutes
  Minimum shared URL evidence     2 posts from 2 accounts

Potential groups are generated from observed connections between
accounts. These indicators do not establish malicious intent, common
ownership, automation, or organizational attribution.

### 3.5 AI-Assisted Claim Extraction

The misinformation detector uses the locally hosted Qwen 3.5 4B model
through Ollama.

It extracts distinct factual claims and classifies them into categories
such as:

-   Incident
-   Vulnerability
-   Malware
-   Data breach
-   Statistic
-   Attribution
-   Other

The model is instructed to extract claims rather than decide whether
they are true or false. Returned JSON is validated, with retry handling
for failed responses.

Claim extraction is not fact-checking. Extracted claims require
subsequent evidence gathering and analyst review.

### 3.6 Evidence-Based Claim Verification

The claim verifier processes claims containing CVE identifiers.

It retrieves vulnerability information from the National Vulnerability
Database (NVD) API and uses Ollama to compare the extracted claim with
the retrieved evidence.

The assessment labels are:

-   `supported`
-   `contradicted`
-   `inconclusive`
-   `not_applicable`

The implementation includes conservative safeguards when evidence is
limited. The current verification module focuses on CVE-related claims.
It does not comprehensively verify non-CVE claims or independently
retrieve all relevant vendor and government advisories.

### 3.7 Integrated Dashboard and Run Workflow

The Streamlit dashboard provides a user-facing workflow to:

-   Enter a topic and date range.
-   Select Telegram, YouTube, or both.
-   Provide public Telegram channel usernames when Telegram is selected.
-   Start the collection and analysis pipeline.
-   Review overview metrics, narrative findings, coordination findings,
    claim extraction and verification outputs, and collected posts.

Each execution creates a separate run directory under `data/runs/`,
containing raw collection files, the normalized dataset, and generated
analysis reports. This keeps outputs from separate runs distinct.

## 4. Technology Stack

  Technology              Purpose
  ----------------------- ------------------------------------------
  Python                  Main development language
  Telethon                Telegram data collection
  YouTube Data API v3     YouTube data collection
  JSON                    Data storage and reporting
  Sentence Transformers   Multilingual text embeddings
  Scikit-learn            DBSCAN clustering and TF-IDF
  NetworkX                Coordination graph analysis
  Ollama                  Local AI inference
  Qwen 3.5 4B             Claim extraction and evidence assessment
  NVD API                 Vulnerability evidence retrieval
  Streamlit               Interactive dashboard
  unittest                Automated testing

## 5. Testing and Validation

The prototype was tested using Python's built-in `unittest` framework.

A total of nine automated tests passed:

-   **Coordination detection: 7 tests.** These cover account grouping,
    confidence assessment, different wording with shared vocabulary,
    minimum shared URL evidence, posts outside and inside the 60-minute
    window, and shared external URL detection.
-   **Narrative detection: 2 tests.** These cover grouping related posts
    and keeping unrelated posts separate.

**Overall result: 9 passed, 0 failed.**

These are controlled functional tests. They do not establish real-world
precision, recall, or detection accuracy.

## 6. Sample Dataset and Analysis Results

The sample run used:

-   **Topic:** `cybersecurity`
-   **Date range:** 1--7 December 2026
-   **Platform selected:** YouTube
-   **Run date:** 7 December 2026

  Metric                                   Result
  -------------------------------------- --------
  Posts collected                              20
  Unique accounts                              19
  Narrative clusters                            2
  Potential coordination groups                 0
  Factual claims extracted                     37
  Posts with claim-extraction failures          1
  CVE-related claims identified                 0

No CVE-related claims were identified in this sample. Consequently, the
CVE-focused verification module did not assess any claims. The 37
extracted claims should not be described as verified.

## 7. Interpretation of Findings

The narrative detector grouped some posts into two clusters based on its
semantic similarity and filtering process. These clusters are candidate
groupings for analyst review and should not be treated as confirmed
narratives without examining the underlying posts.

The coordination detector did not identify any groups that met its
current evidence thresholds. This is not proof that coordinated activity
was absent. The result is limited by the size and platform scope of the
sample, as well as the detector's reliance on content similarity,
posting times, and shared URLs.

The claim extraction module extracted 37 factual claims, while one post
encountered an extraction failure. The verification module identified no
CVE-related claims to assess. Therefore, no conclusion about the truth
or falsity of the general claims can be drawn from this run.

Overall, the sample demonstrates that the integrated workflow can
collect records, normalize them, run the implemented analysis modules,
and produce reports. The sample is not a statistically representative
evaluation of detection performance.

## 8. Limitations and Risks

### Collection Coverage

The prototype currently supports Telegram and YouTube only. Collection
coverage depends on API access, available public content, search
behavior, date limits, and platform restrictions. The system does not
provide comprehensive coverage of all posts or accounts discussing a
topic.

### Narrative Detection

Semantic similarity does not guarantee that two posts refer to the same
real-world event. Clustering thresholds and keyword heuristics may
produce false positives or miss paraphrased claims. Small datasets also
limit meaningful trend analysis.

### Coordinated Activity Detection

Similar text and timing can result from legitimate reporting, copied
announcements, common sources, or breaking news. The current method does
not establish account ownership, automation, intent, or organizational
attribution.

Account creation dates, profile image reuse, and broader
amplification-network analysis are not currently implemented.

### AI-Assisted Claim Extraction

The language model may omit details, misinterpret context, or generate
inaccurate claim summaries. Extraction failures demonstrate that the
process is not completely reliable. Human review is required.

### Claim Verification

The current verification process focuses on CVE-related claims using NVD
evidence. It does not comprehensively verify non-CVE claims or
independently retrieve all relevant vendor and government advisories.
AI-generated verdicts and confidence labels are not ground truth.

### Dataset Size and Evaluation

The sample run is small and is insufficient for measuring detection
accuracy, precision, recall, or false-positive and false-negative rates.
The current results should be treated as preliminary functional results
rather than statistically validated performance.

## 9. Recommended Improvements

Future development should focus on:

1.  Expanding platform coverage where permitted by official APIs and
    platform policies.
2.  Increasing dataset size across different topics, date ranges, and
    activity levels.
3.  Building a labeled dataset to evaluate precision, recall, and
    false-positive and false-negative rates.
4.  Improving multilingual and cross-platform narrative matching,
    including paraphrased content.
5.  Incorporating additional coordination indicators such as account
    creation dates, profile image reuse, repeated timing patterns, and
    amplification behavior.
6.  Integrating authoritative vendor advisories, government
    cybersecurity bulletins, and other relevant evidence sources.
7.  Improving claim decomposition, evidence mapping, and human review
    workflows.
8.  Enhancing visualization of narrative volume, platform distribution,
    timelines, and potential account relationships.

## 10. Conclusion

The project demonstrates a modular SOCMINT workflow that combines
automated public data collection, text analysis, coordinated activity
indicators, AI-assisted claim extraction, and evidence-based assessment
of selected CVE-related claims.

The prototype completed its nine automated tests and generated
structured analysis reports using a sample dataset. The integrated
dashboard provides a workflow for initiating runs and reviewing their
outputs.

The sample results are preliminary and highlight limitations in
collection coverage, dataset size, narrative detection, coordination
analysis, and claim verification. The system is designed to support
analysts by identifying potential patterns, organizing collected
information, and presenting supporting evidence. Final judgments
regarding misinformation, coordinated activity, and attribution remain
the responsibility of human analysts.
