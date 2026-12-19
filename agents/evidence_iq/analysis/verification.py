"""Citation integrity and evidence coverage. Semantic judgments remain separate."""
from hashlib import sha256

STATUSES = {"supported", "conflicting", "insufficient evidence", "invalid citation"}


def claim_id(text):
    return sha256(text.encode()).hexdigest()[:16]


def validate_claim(claim, evidence_by_id, semantic_status=None):
    text = claim["text"]
    ids = list(dict.fromkeys(claim.get("evidence_ids", [])))
    missing = [i for i in ids if i not in evidence_by_id]
    sources = [evidence_by_id[i] for i in ids if i in evidence_by_id]
    if missing:
        status = "invalid citation"
    elif not sources:
        status = "insufficient evidence"
    elif semantic_status in {"supported", "conflicting", "insufficient evidence"}:
        status = semantic_status
    elif any(text.strip() and text.strip() in s["text"] for s in sources):
        status = "supported"  # Exact quotation only, not a paraphrase.
    else:
        status = "insufficient evidence"
    return {"claim_id": claim_id(text), "text": text, "evidence_ids": ids,
            "sources": sources, "status": status}


def coverage(claims):
    counts = {s: sum(c["status"] == s for c in claims) for s in STATUSES}
    total = len(claims)
    return {"total": total, "supported": counts["supported"], "conflicting": counts["conflicting"],
            "unsupported": counts["insufficient evidence"], "invalid_citations": counts["invalid citation"],
            "evidence_coverage": round(100 * counts["supported"] / total, 2) if total else None}
