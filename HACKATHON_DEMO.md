# EvidenceIQ · 90-second demo

## 0–20 seconds

Teams often have several versions of the same financial story. EvidenceIQ finds the source passages and shows where records disagree.

## 20–45 seconds

Select EvidenceIQ in ADK Web. Ask “What is the company's annual revenue?” Then ask “Compare revenue across all documents.” Point to the annual report's INR 50 crore and the financial records and meeting transcript's INR 45 crore.

## 45–70 seconds

Ask “Calculate the total quarterly revenue.” The deterministic tool adds 10, 12, 11 and 12 crore. Ask “Perform a complete autonomous audit.” Show the discrepancy, source references, evidence coverage and recommended reconciliation.

## 70–90 seconds

Research retrieves source passages, Audit compares values, Verification checks citations and semantic support, and Report assembles the result. The orchestrator routes each request through the relevant ADK stages. The system preserves the disagreement for human review. Try “Compare available policy versions” to show source-linked changes.

## Technical notes

Gemini Hydrogen provides structured reasoning when available. Gemini embeddings, NumPy, BM25 and reciprocal rank fusion retrieve evidence. Decimal calculations verify totals. If generation is unavailable, the demo labels the fallback and presents source extracts. Future work includes durable session storage, OCR and the Navy & Champagne frontend.
