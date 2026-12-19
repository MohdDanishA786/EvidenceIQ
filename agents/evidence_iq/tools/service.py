"""ADK tools. Session state holds uploads; indexes are bounded and session-keyed."""
import base64
import hashlib
import os
from collections import OrderedDict
from pathlib import Path
from threading import RLock

from google.adk.tools import ToolContext

from ..config import settings
from ..ingestion.parser import ingest, safe_name
from ..retrieval.index import Index

DEMO = Path(__file__).resolve().parents[1] / "demo_data"
_cache = OrderedDict()
_lock = RLock()


def _key(ctx):
    return (ctx.session.app_name, ctx.session.user_id, ctx.session.id)


def _index(ctx):
    uploads = ctx.state.get("evidence_uploads", [])
    signature = hashlib.sha256(repr(uploads).encode()).hexdigest()
    key = (_key(ctx), signature)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        documents = [ingest(p.name, p.read_bytes()) for p in sorted(DEMO.iterdir())
                     if p.suffix.lower() in {".pdf", ".csv", ".xlsx", ".txt"}]
        documents.extend(ingest(u["name"], base64.b64decode(u["data"])) for u in uploads)
        index = Index(documents)
        api_key = os.getenv("GOOGLE_API_KEY", "")
        if api_key and not api_key.startswith("paste-"):
            index.enable_vectors()
        _cache[key] = (documents, index)
        while len(_cache) > 32:
            _cache.popitem(last=False)
        return _cache[key]


def list_documents(tool_context: ToolContext) -> dict:
    """List the documents available in this session and retrieval mode."""
    docs, index = _index(tool_context)
    return {"documents": [d.metadata() for d in docs], "retrieval_mode": index.mode}


def document_metadata(document_id: str, tool_context: ToolContext) -> dict:
    """Get metadata for a document by its exact document ID."""
    docs, _ = _index(tool_context)
    return next((d.metadata() for d in docs if d.document_id == document_id), {"error": "Document not found"})


def search_evidence(query: str, tool_context: ToolContext, top_k: int = settings.top_k) -> dict:
    """Search evidence across all session documents using a focused query."""
    _, index = _index(tool_context)
    results = index.search(query, max(1, min(top_k, 30)))
    return {"retrieval_mode": index.mode, "evidence": [e.to_dict() for e in results]}


def search_documents(query: str, document_ids: list[str], tool_context: ToolContext) -> dict:
    """Search across the specified document IDs."""
    _, index = _index(tool_context)
    return {"retrieval_mode": index.mode,
            "evidence": [e.to_dict() for e in index.search(query, document_ids=set(document_ids))]}


def get_evidence(evidence_id: str, tool_context: ToolContext) -> dict:
    """Retrieve the exact evidence text and source location by evidence ID."""
    _, index = _index(tool_context)
    return next((e.to_dict() for e in index.items if e.evidence_id == evidence_id), {"error": "Evidence not found"})


def inspect_records(document_id: str, tool_context: ToolContext, limit: int = 20) -> dict:
    """Inspect spreadsheet or CSV records with original row and sheet locations."""
    docs, _ = _index(tool_context)
    doc = next((d for d in docs if d.document_id == document_id), None)
    if not doc or doc.file_type not in {"xlsx", "csv"}:
        return {"error": "Spreadsheet or CSV document not found"}
    return {"records": [e.to_dict() for e in doc.evidence[:max(1, min(limit, 100))]]}


def import_attachment(filename: str, tool_context: ToolContext) -> dict:
    """Import a file attached to the current user message. Supply its original filename."""
    content = tool_context.user_content
    parts = getattr(content, "parts", None) or []
    blobs = [p.inline_data for p in parts if getattr(p, "inline_data", None) and p.inline_data.data]
    if len(blobs) != 1:
        return {"error": "Exactly one inline file attachment is required. Use bundled demo documents if uploads are unavailable."}
    try:
        data = blobs[0].data
        doc = ingest(filename, data)
        docs, _ = _index(tool_context)
        if any(d.document_id == doc.document_id for d in docs):
            return {"error": "Duplicate document"}
        uploads = list(tool_context.state.get("evidence_uploads", []))
        if sum(len(base64.b64decode(u["data"])) for u in uploads) + len(data) > settings.max_bytes:
            return {"error": "Session upload limit exceeded"}
        uploads.append({"name": safe_name(filename), "data": base64.b64encode(data).decode()})
        tool_context.state["evidence_uploads"] = uploads
        return doc.metadata()
    except ValueError as exc:
        return {"error": str(exc)}


def delete_upload(document_id: str, tool_context: ToolContext) -> dict:
    """Delete an uploaded document from this session and evict its cached indexes."""
    from ..ingestion.parser import digest
    uploads = list(tool_context.state.get("evidence_uploads", []))
    remaining = [u for u in uploads if digest(base64.b64decode(u["data"])) != document_id]
    if len(remaining) == len(uploads):
        return {"error": "Uploaded document not found. Bundled documents cannot be deleted."}
    tool_context.state["evidence_uploads"] = remaining
    key = _key(tool_context)
    with _lock:
        for cache_key in list(_cache):
            if cache_key[0] == key:
                del _cache[cache_key]
    return {"deleted": document_id}


def calculate_numbers(operation: str, values: list[str], reported: str | None = None,
                      source_references: list[str] | None = None) -> dict:
    """Calculate decimal arithmetic with an explicit operation and optional reported value."""
    from decimal import DecimalException
    from ..analysis.numbers import calculate
    try:
        return calculate(operation, values, reported, source_references)
    except (ValueError, DecimalException):
        return {"error": "Invalid operands or operation."}


def inspect_all_evidence(tool_context: ToolContext, limit: int = 200) -> dict:
    """Inspect bounded source passages across the current session."""
    _, index = _index(tool_context)
    n = max(1, min(limit, 200))
    return {"evidence": [e.to_dict() for e in index.items[:n]],
            "truncated": len(index.items) > n, "retrieval_mode": index.mode}


def sum_spreadsheet_column(document_id: str, column: str, tool_context: ToolContext,
                           sheet: str | None = None) -> dict:
    """Sum a named CSV/XLSX column using decimal arithmetic and cite each source row."""
    from decimal import DecimalException
    from ..analysis.numbers import calculate, decimal
    docs, _ = _index(tool_context)
    doc = next((d for d in docs if d.document_id == document_id), None)
    if not doc or doc.file_type not in {"csv", "xlsx"}:
        return {"error": "Spreadsheet or CSV document not found."}
    rows = [e for e in doc.evidence if sheet is None or e.sheet == sheet]
    sheets = {e.sheet for e in rows}
    if len(sheets) > 1:
        return {"error": "Specify a sheet."}
    if not rows:
        return {"error": "No rows found."}
    headers = [x.strip().casefold() for x in rows[0].text.split("|")]
    if column.strip().casefold() not in headers:
        return {"error": "Column not found."}
    index = headers.index(column.strip().casefold())
    values, refs = [], []
    try:
        for row in rows[1:]:
            cells = row.text.split("|")
            if index >= len(cells) or not cells[index].strip():
                continue
            values.append(str(decimal(cells[index].strip())))
            refs.append(row.evidence_id)
        return calculate("add", values, references=refs)
    except (ValueError, DecimalException):
        return {"error": "Column contains invalid numeric values."}
