"""Bound model turns per ADK invocation."""
from google.adk.models import LlmResponse
from google.genai import types


def limit_model_calls(callback_context, llm_request):
    key = "temp:evidence_iq_model_calls"
    calls = callback_context.state.get(key, 0)
    if calls >= 8:
        return LlmResponse(content=types.Content(role="model", parts=[
            types.Part(text="The investigation reached its execution limit. Please narrow the question.")]))
    callback_context.state[key] = calls + 1
    return None
