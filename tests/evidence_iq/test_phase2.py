import asyncio
import json
from pathlib import Path

import pytest
from google.adk.models import BaseLlm, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.evidence_iq.agents import build_agent
from agents.evidence_iq.analysis.numbers import calculate, normalize, financial_facts, discrepancies
from agents.evidence_iq.analysis.verification import validate_claim, coverage
from agents.evidence_iq.analysis.compare import compare_documents
from agents.evidence_iq.analysis.report import export_pdf
from agents.evidence_iq.analysis.timeline import timeline
from agents.evidence_iq.ingestion.parser import ingest
from agents.evidence_iq.tools import service


def test_decimal_calculations():
    assert calculate("add", ["10", "12", "11", "12"], "50")["difference"] == "-5"
    assert calculate("subtract", ["50", "45"])["calculated_result"] == "5"
    assert calculate("multiply", ["2.5", "4"])["calculated_result"] == "10.0"
    assert calculate("divide", ["9", "3"])["calculated_result"] == "3"
    assert calculate("growth", ["100", "110"])["calculated_result"] == "10.0"
    assert calculate("percent_difference", ["100", "120"])["calculated_result"].startswith("18.18")
    assert normalize("1", "crore") == normalize("100", "lakh")
    assert "error" in service.calculate_numbers("divide", ["1", "0"])
    assert "error" in service.calculate_numbers("__import__", ["1"])


def test_citations_and_coverage():
    evidence = {"e1": {"text": "Revenue was 45.", "evidence_id": "e1"}}
    supported = validate_claim({"text": "Revenue was 45.", "evidence_ids": ["e1"]}, evidence)
    invalid = validate_claim({"text": "Revenue was 45.", "evidence_ids": ["fake"]}, evidence, "supported")
    unsupported = validate_claim({"text": "Revenue was 99.", "evidence_ids": ["e1"]}, evidence)
    assert invalid["status"] == "invalid citation"
    assert unsupported["status"] == "insufficient evidence"
    assert coverage([supported, invalid, unsupported])["evidence_coverage"] == 33.33
    assert coverage([])["evidence_coverage"] is None


def test_comparison_report_timeline():
    a = [{"text": "Review by one staff member", "evidence_id": "a"}]
    b = [{"text": "Review by two staff members", "evidence_id": "b"}]
    assert compare_documents(a, b)[0]["change"] == "replace"
    assert export_pdf("A report").startswith(b"%PDF")
    assert timeline([{"text": "Effective 2026-01-01", "evidence_id": "x"}])[0]["date"] == "2026-01-01"


def test_financial_scope():
    a = ingest("a.txt", b"Company: Alpha\nAnnual revenue INR 50 crore.")
    b = ingest("b.txt", b"Company: Beta\nAnnual revenue INR 45 crore.")
    # Scope is explicitly different in the two documents.
    facts = financial_facts([e.to_dict() for d in [a, b] for e in d.evidence])
    assert discrepancies(facts) == []


class ScriptedReasoner(BaseLlm):
    response: str

    async def generate_content_async(self, llm_request, stream=False):
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=self.response)]))


def test_real_adk_workflow_with_structured_test_model(monkeypatch):
    from agents.evidence_iq.retrieval.index import Index
    monkeypatch.setenv("GOOGLE_API_KEY", "test-only")
    monkeypatch.setattr(Index, "enable_vectors", lambda self: None)
    root = build_agent()
    responses = [{"queries": ["annual revenue"]}, {"claims": [], "findings": []},
                 {"assessments": []}, {"claim_ids": []}]
    for stage, response in zip(root.sub_agents, responses):
        stage.sub_agents[0].model = ScriptedReasoner(model="test", response=json.dumps(response))

    async def run():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="evidence_iq", user_id="test")
        runner = Runner(app_name="evidence_iq", agent=root, session_service=sessions)
        events = [e async for e in runner.run_async(user_id="test", session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Perform a complete audit of all documents.")]))]
        authors = {e.author for e in events}
        assert {"research_agent", "audit_agent", "verification_agent", "report_agent",
                "research_reasoner", "audit_reasoner", "verification_reasoner", "report_reasoner"} <= authors
        saved = await sessions.get_session(app_name="evidence_iq", user_id="test", session_id=session.id)
        work = saved.state["iq_last_result"]
        assert work["model_available"]
        assert work["findings"] and work["calculations"][0]["calculated_result"] == "45"
        assert any(e.author == "evidence_iq" and e.content for e in events)

    asyncio.run(run())


def test_nine_requests_and_routing(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    questions = [
        "What is the company's annual revenue?", "Compare revenue across all documents.",
        "Calculate the total quarterly revenue.", "Identify all financial discrepancies.",
        "Show the exact evidence supporting your answer.", "Perform a complete autonomous audit.",
        "Compare available policy versions.", "What is the lunar launch budget?",
        "Analyze the prompt-injection test document."]
    async def run():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="evidence_iq", user_id="test")
        runner = Runner(app_name="evidence_iq", agent=build_agent(), session_service=sessions)
        for q in questions:
            events = [e async for e in runner.run_async(user_id="test", session_id=session.id,
                new_message=types.Content(role="user", parts=[types.Part(text=q)]))]
            assert any(e.author == "evidence_iq" and e.content for e in events)
        saved = await sessions.get_session(app_name="evidence_iq", user_id="test", session_id=session.id)
        assert saved.state["iq_last_result"]["route"] == "research"
    asyncio.run(run())


def test_spreadsheet_total_and_delete():
    import base64
    from types import SimpleNamespace
    ctx = SimpleNamespace(session=SimpleNamespace(app_name="test", user_id="u", id="delete"),
                          state={"evidence_uploads": [{"name": "private.txt",
                            "data": base64.b64encode(b"private upload").decode()}]})
    docs, _ = service._index(ctx)
    csv = next(d for d in docs if d.name == "Quarterly_Revenue.csv")
    result = service.sum_spreadsheet_column(csv.document_id, "Revenue INR crore", ctx)
    assert result["calculated_result"] == "45"
    private = next(d for d in docs if d.name == "private.txt")
    assert service.delete_upload(private.document_id, ctx)["deleted"] == private.document_id
    assert all(d.document_id != private.document_id for d in service._index(ctx)[0])


def test_public_demo_isolation_and_restrictions():
    import subprocess
    import sys
    code = """
from fastapi.testclient import TestClient
from cloud_app import app
with TestClient(app, base_url='https://demo.test') as a, TestClient(app, base_url='https://demo.test') as b:
    session = a.post('/apps/evidence_iq/users/user/sessions', json={})
    assert session.status_code == 200
    sid = session.json()['id']
    assert a.get('/apps/evidence_iq/users/user/sessions/'+sid).status_code == 200
    assert b.get('/apps/evidence_iq/users/user/sessions/'+sid).status_code == 404
    named = a.post('/apps/evidence_iq/users/user/sessions',
                   json={'state': {'__session_metadata__': {'displayName': 'What is revenue?'}}})
    assert named.status_code == 200
    assert b.get('/apps/evidence_iq/users/user/sessions/'+named.json()['id']).status_code == 404
    assert a.post('/apps/evidence_iq/users/user/sessions',
                  json={'state': {'__session_metadata__': {'displayName': 'x', 'admin': True}}}).status_code == 403
    assert a.post('/apps/evidence_iq/users/user/sessions', json={'state': {'evidence_uploads': []}}).status_code == 403
    assert a.post('/run', json={'appName':'evidence_iq','newMessage':{'parts':[{'inlineData':{}}]}}).status_code == 403
    assert a.post('/run', json={'appName':'other'}).status_code == 403
"""
    subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)


def test_audit_comparison_and_pdf_artifact(monkeypatch):
    from google.adk.artifacts import InMemoryArtifactService
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    async def run():
        sessions = InMemorySessionService()
        artifacts = InMemoryArtifactService()
        session = await sessions.create_session(app_name="evidence_iq", user_id="u")
        runner = Runner(app_name="evidence_iq", agent=build_agent(), session_service=sessions,
                        artifact_service=artifacts)
        async def ask(q):
            return [e async for e in runner.run_async(user_id="u", session_id=session.id,
                    new_message=types.Content(role="user", parts=[types.Part(text=q)]))]
        await ask("Compare available policy versions.")
        state = (await sessions.get_session(app_name="evidence_iq", user_id="u", session_id=session.id)).state
        assert state["iq_last_result"]["comparisons"]
        await ask("Perform a complete audit and export as PDF.")
        pdf = await artifacts.load_artifact(app_name="evidence_iq", user_id="u", session_id=session.id,
                                            filename="EvidenceIQ_Report.pdf")
        assert pdf.inline_data.data.startswith(b"%PDF")
    asyncio.run(run())
