# EvidenceIQ final report

## Implementation

The existing ingestion and hybrid index were extended with an ADK orchestrator and Research, Audit, Verification and Report agents. Each stage executes through ADK. Structured Gemini reasoners plan queries, propose findings, assess semantic support and order claims. Real ADK FunctionTools execute retrieval and decimal calculations. Citation IDs are checked against source passages. The workflow bounds retrieval, corrective searches and model calls.

The application includes source-linked policy comparison, explicit ISO-date extraction, PDF export, evidence coverage, session upload deletion and a restricted public-demo Cloud Run entry point. Financial comparison recognizes INR units and matching period and metric labels. Unknown entity or accounting scope is flagged for review.

## Verification

- Offline suite returned **26 passed, 3 skipped**, with PyMuPDF deprecation warnings.
- Explicit live suite returned **1 passed, 2 failed, 0 skipped**. The embedding test passed. Generation and live ADK generation failed.
- Direct Hydrogen requests returned HTTP 504 or timed out, including a low-thinking retry.
- Live `gemini-embedding-001` returned 3,072 dimensions and successfully embedded a batch.
- A live ADK audit ran all four specialized stages using **hybrid retrieval**. Hydrogen was unavailable, so the response used extractive evidence and deterministic calculations.
- Offline ADK tests verified the structured reasoner path with test-only model responses. Nine example requests were exercised offline. Public API tests verified session isolation, upload rejection and the audit and PDF artifact workflow.
- The local public-demo ADK UI and session endpoints responded successfully. Browser-driven live chat and live model-generated citations remain unverified.

## Files and dependencies

New application modules are under `agents/evidence_iq/`, including `agents.py`, `analysis/`, `tools/`, `retrieval/`, `ingestion/`, `security/` and eight fictional demo files. Tests are under `tests/evidence_iq/`. Cloud files include `cloud_app.py`, `Dockerfile`, `.dockerignore` and `deploy_cloud.sh`. Documentation includes `README.md`, `EVIDENCEIQ.md`, `HACKATHON_DEMO.md` and this report. Root requirements and environment examples were updated.

Verified Python 3.12.16, ADK 2.17.0, Google Gen AI 3.12.0, FastAPI 0.168.3, PyMuPDF 1.26.7, OpenPyXL 3.1.5, Pandas 3.1.2, NumPy 2.5.5, rank-bm25 0.2.2, ReportLab 5.1.3 and pytest 9.2.0. Pip check passed.

## Deployment and repository

Cloud Run deployment has **not** been performed. The local Google Cloud CLI is absent and no local Cloud credentials were found. The signed-in Chrome console opened the target project and displayed billing information. Cloud Shell requested authorization to use Google Cloud credentials. Project IAM and deployment readiness remain unverified. No public application URL exists.

The Cloud Shell script checks billing and uses Secret Manager, zero minimum instances and one maximum instance. Run it from an authenticated Cloud Shell after cloning the published repository. Verify the returned URL and a real audit before announcing the service.

The [public EvidenceIQ repository](https://github.com/MohdDanishA786/EvidenceIQ) was created under the verified user account. Public visibility and the main branch were verified. The staged files passed a credential scan.

## Security and limitations

Public mode rejects uploads and custom session state, scopes sessions to a random secure browser cookie, limits requests and caps session creation. Local session history can retain deleted uploads. Public users should avoid confidential information. The demo has ephemeral session storage and process-local limits. Model-based semantic comparisons depend on provider availability. Extraction can miss implicit claims and financial contexts. Coverage is a measure of evaluated claims, not a probability of truth.

The React frontend, OCR and direct video processing are deferred. No public Cloud Run service has been verified. No credentials are included in the repository.

## Remaining steps

Authenticate to the target Google Cloud project in Cloud Shell, verify billing and IAM, and run the deployment script. Enter the Gemini key securely if the project has no matching secret. Recheck Hydrogen generation and the live audit after deployment. The service may incur Cloud Run, Cloud Build and API usage charges.
