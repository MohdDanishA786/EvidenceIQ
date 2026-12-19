"""Cloud Run entry point for the ADK Web demo."""
import os
import hashlib
import json
import re
import secrets
import time
from collections import deque
from pathlib import Path
from threading import Lock

from fastapi import Request
from fastapi.responses import JSONResponse
from google.adk.cli.fast_api import get_fast_api_app

os.environ["EVIDENCE_PUBLIC_DEMO"] = "1"
app = get_fast_api_app(
    agents_dir=str(Path(__file__).resolve().parent / "agents"),
    web=True, use_local_storage=False, session_service_uri="memory://",
    artifact_service_uri="memory://", max_llm_calls=5,
)
_requests = deque()
_sessions_created = 0
_lock = Lock()


def contains_attachment(value):
    if isinstance(value, dict):
        return any(k in {"inlineData", "inline_data", "fileData", "file_data"} or contains_attachment(v)
                   for k, v in value.items())
    if isinstance(value, list):
        return any(contains_attachment(v) for v in value)
    return False


@app.middleware("http")
async def public_demo_limits(request: Request, call_next):
    global _sessions_created
    path = request.url.path
    token = request.cookies.get("evidence_session", "")
    if not re.fullmatch(r"[a-f0-9]{64}", token):
        token = secrets.token_hex(32)
    user = hashlib.sha256(token.encode()).hexdigest()
    match = re.match(r"^/apps/evidence_iq/users/[^/]+", path)
    if match:
        path = "/apps/evidence_iq/users/" + user + path[match.end():]
        request.scope["path"] = path
        request.scope["raw_path"] = path.encode()
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        session_create = path == "/apps/evidence_iq/users/" or (
            path.startswith("/apps/evidence_iq/users/") and path.endswith("/sessions"))
        if path not in {"/run", "/run_sse"} and not session_create:
            return JSONResponse({"error": "Operation unavailable in the public demo."}, status_code=403)
        try:
            length = int(request.headers.get("content-length", "0") or 0)
        except ValueError:
            return JSONResponse({"error": "Invalid request length."}, status_code=400)
        if length > 32768:
            return JSONResponse({"error": "Request too large."}, status_code=413)
        body = await request.body()
        if len(body) > 32768:
            return JSONResponse({"error": "Request too large."}, status_code=413)
        if session_create:
            try:
                session_payload = json.loads(body or b"{}")
            except ValueError:
                return JSONResponse({"error": "Invalid session request."}, status_code=400)
            if not isinstance(session_payload, dict):
                return JSONResponse({"error": "Invalid session request."}, status_code=400)
            state = session_payload.get("state")
            if state is not None and not isinstance(state, dict):
                return JSONResponse({"error": "Custom session state is disabled."}, status_code=403)
            if state:
                metadata = state.get("__session_metadata__")
                if (set(state) != {"__session_metadata__"} or not isinstance(metadata, dict)
                    or set(metadata) != {"displayName"} or not isinstance(metadata["displayName"], str)
                    or len(metadata["displayName"]) > 200):
                    return JSONResponse({"error": "Custom session state is disabled."}, status_code=403)
            with _lock:
                if _sessions_created >= 500:
                    return JSONResponse({"error": "Demo session capacity reached."}, status_code=429)
                _sessions_created += 1
        if path in {"/run", "/run_sse"}:
            try:
                payload = await request.json()
            except ValueError:
                return JSONResponse({"error": "Invalid request."}, status_code=400)
            if not isinstance(payload, dict) or payload.get("appName", payload.get("app_name")) != "evidence_iq" or contains_attachment(payload):
                return JSONResponse({"error": "Only the bundled demo is available."}, status_code=403)
            payload["userId"] = user
            payload.pop("user_id", None)
            request._body = json.dumps(payload).encode()
            request.scope["headers"] = [(k, v) for k, v in request.scope["headers"] if k != b"content-length"] + [
                (b"content-length", str(len(request._body)).encode())]
            with _lock:
                now = time.monotonic()
                while _requests and now - _requests[0] > 60:
                    _requests.popleft()
                if len(_requests) >= 12:
                    return JSONResponse({"error": "Demo request limit reached. Try again in a minute."}, status_code=429)
                _requests.append(now)
    if path.startswith(("/debug", "/eval", "/dev/apps")):
        return JSONResponse({"error": "Unavailable in the public demo."}, status_code=403)
    response = await call_next(request)
    response.set_cookie("evidence_session", token, httponly=True, secure=True, samesite="lax")
    return response
