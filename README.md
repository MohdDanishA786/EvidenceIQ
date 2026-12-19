# EvidenceIQ

**Don't just get answers. Get proof.**

[Open the public EvidenceIQ demo](https://evidence-iq-73517144047.asia-south1.run.app)

EvidenceIQ investigates documents, traces claims to original passages, and audits conflicting financial records. Built for Gemini 4 Build Day, Track 03 — Read Everything.

## Architecture

```mermaid
flowchart TD
  U[ADK Web UI] --> O[Orchestrator]
  O --> R[Research agent]
  R --> H[Hybrid retrieval]
  H --> V[NumPy cosine + Gemini embeddings]
  H --> B[BM25]
  V --> F[Reciprocal rank fusion]
  B --> F
  R --> A[Audit agent when relevant]
  R --> Q[Verification agent]
  A --> Q
  Q --> P[Report agent]
  P --> O
```

The orchestrator executes specialized ADK agents. Research rewrites and retrieves queries, audit compares records and runs deterministic decimal checks, verification validates source IDs and assesses semantic support, and reporting assembles cited findings. Gemini reasoners use structured outputs. When generation is unavailable, the workflow labels the limitation and returns extractive evidence and deterministic calculations.

## Features

- PDF, CSV, XLSX and UTF-8 text ingestion with source locations
- Session-scoped retrieval, BM25, cosine similarity, RRF and embedding caching
- Structured claim verification, evidence coverage and numerical discrepancy checks
- Autonomous audit, policy version comparison and PDF artifact export
- Explicit ISO-date extraction and original evidence references
- Public demo mode with upload restrictions, isolated browser sessions and request limits

## Local setup

Python 3.12 is required.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp -n .env.example .env
```

Edit `.env` locally with your Gemini API key. Set `GOOGLE_GENAI_USE_ENTERPRISE=0`, `GOOGLE_CLOUD_PROJECT=gdp-event-zjnbou` and `GOOGLE_CLOUD_LOCATION=asia-south1`. Never commit credentials.

```bash
dotenv -f .env run -- adk web --port 8080 agents
```

Select `evidence_iq` at http://127.0.0.1:8080. The bundled fictional documents load automatically. Configure `EVIDENCE_MODEL`, `EVIDENCE_EMBEDDING_MODEL`, `EVIDENCE_TOP_K`, `EVIDENCE_CHUNK_SIZE`, `EVIDENCE_CHUNK_OVERLAP` and `EVIDENCE_MAX_BYTES` as needed.

## Try it

- What is the company's annual revenue?
- Compare revenue across all documents.
- Calculate the total quarterly revenue.
- Perform a complete autonomous audit.
- Compare available policy versions.
- Export the audit as a PDF.

The annual report states INR 50 crore. Financial records, meeting minutes and the quarterly total indicate INR 45 crore. The INR 5 crore difference needs reconciliation.

## Tests

```bash
python -m pytest -q tests/evidence_iq
dotenv -f .env run -- env EVIDENCE_LIVE_TESTS=1 python -m pytest -q tests/evidence_iq/test_live.py --tb=no
```

Live checks require a key and can incur API usage. Offline tests exercise real ADK stages with deterministic test-only model responses.

## Cloud Run

Clone this repository in authenticated Google Cloud Shell and run

```bash
bash deploy_cloud.sh
```

The script checks existing project billing, enables required APIs, uses Secret Manager and deploys a public demo in `asia-south1` with zero minimum and one maximum instance. It requires Cloud Run, Cloud Build, Artifact Registry, Secret Manager and service-account IAM permissions. It prompts securely for a key if the secret is absent. No billing account is created. See [Google Cloud deployment reference](https://cloud.google.com/sdk/gcloud/reference/run/deploy).

## Security and limitations

Treat document content as untrusted. The public demo accepts only bundled data and uses an anonymous browser cookie for session isolation. Do not enter confidential information. Local uploads are stored in ADK session state and history. Deleting an upload removes it from active retrieval, while existing session history may retain prior content. Delete the session to remove its stored history.

The system flags potential numerical conflicts for review. Entity and accounting scope may require human confirmation. Evidence coverage measures supported claims divided by evaluated claims and is not a probability of correctness. Scanned PDFs are flagged for OCR. OCR, direct video processing and a custom React frontend are deferred. Cloud Run session memory is ephemeral. Model availability depends on the API provider. See [FINAL_REPORT.md](FINAL_REPORT.md) for verified status.
