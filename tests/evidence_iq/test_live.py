"""Explicit opt-in live checks. Never print keys or raw provider errors."""
import os
import pytest

pytestmark = pytest.mark.skipif(os.getenv("EVIDENCE_LIVE_TESTS") != "1",
                                reason="Live Gemini tests require explicit opt-in")


def test_generation():
    from google import genai
    from agents.evidence_iq.config import settings
    from google.genai import types
    client = genai.Client(http_options=types.HttpOptions(timeout=15000,
                          retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        result = client.models.generate_content(model=settings.model, contents="Reply with OK.")
        assert result.text
    finally:
        client.close()


def test_embedding():
    from agents.evidence_iq.retrieval.index import embed
    from agents.evidence_iq.config import settings
    assert len(embed("test", settings.embedding_model, "RETRIEVAL_QUERY")) > 0


def test_live_adk_audit():
    import asyncio
    import logging
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from agents.evidence_iq.agents import build_agent

    async def run():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="evidence_iq", user_id="live")
        runner = Runner(app_name="evidence_iq", agent=build_agent(), session_service=sessions)
        async with asyncio.timeout(75):
            events = [e async for e in runner.run_async(user_id="live", session_id=session.id,
                new_message=types.Content(role="user", parts=[types.Part(text="Perform a complete audit of all documents.")]))]
        saved = await sessions.get_session(app_name="evidence_iq", user_id="live", session_id=session.id)
        work = saved.state["iq_last_result"]
        assert work["retrieval_mode"] == "hybrid", "Live hybrid retrieval unavailable"
        assert work["model_available"], "Hydrogen generation unavailable during ADK audit"
        assert {"research_agent", "audit_agent", "verification_agent", "report_agent"} <= {e.author for e in events}

    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(run())
    finally:
        logging.disable(previous)
