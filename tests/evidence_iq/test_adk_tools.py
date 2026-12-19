"""Exercise ADK tool dispatch with a deterministic test-only model."""
import asyncio

from google.adk.agents import Agent
from google.adk.models import BaseLlm, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.evidence_iq.security.limits import limit_model_calls
from agents.evidence_iq.tools.service import list_documents


class ToolTestModel(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        has_result = any(p.function_response for c in llm_request.contents for p in (c.parts or []))
        part = (types.Part(text="Done") if has_result else
                types.Part(function_call=types.FunctionCall(name="list_documents", args={})))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def test_adk_tool_dispatch(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    async def run():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="test", user_id="u")
        agent = Agent(name="test_agent", model=ToolTestModel(model="test"),
                      tools=[list_documents], before_model_callback=limit_model_calls)
        runner = Runner(app_name="test", agent=agent, session_service=sessions)
        events = [e async for e in runner.run_async(user_id="u", session_id=session.id,
                  new_message=types.Content(role="user", parts=[types.Part(text="List documents")]))]
        responses = [p.function_response for e in events if e.content
                     for p in (e.content.parts or []) if p.function_response]
        assert len(responses) == 1
        assert len(responses[0].response["documents"]) == 8

    asyncio.run(run())


class ImportTestModel(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        has_result = any(p.function_response for c in llm_request.contents for p in (c.parts or []))
        part = (types.Part(text="Done") if has_result else
                types.Part(function_call=types.FunctionCall(name="import_attachment", args={"filename": "private.txt"})))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def test_adk_inline_import(monkeypatch):
    from agents.evidence_iq.tools.service import import_attachment
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    async def run():
        sessions = InMemorySessionService()
        session = await sessions.create_session(app_name="test", user_id="u")
        agent = Agent(name="test_agent", model=ImportTestModel(model="test"), tools=[import_attachment])
        runner = Runner(app_name="test", agent=agent, session_service=sessions)
        events = [e async for e in runner.run_async(user_id="u", session_id=session.id,
                  new_message=types.Content(role="user", parts=[
                      types.Part(text="Import private.txt"),
                      types.Part(inline_data=types.Blob(mime_type="text/plain", data=b"Private evidence"))]))]
        responses = [p.function_response for e in events if e.content
                     for p in (e.content.parts or []) if p.function_response]
        assert responses[0].response["name"] == "private.txt"
        saved = await sessions.get_session(app_name="test", user_id="u", session_id=session.id)
        assert len(saved.state["evidence_uploads"]) == 1

    asyncio.run(run())
