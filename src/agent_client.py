from __future__ import annotations

from collections.abc import Iterable

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from src.config import Settings
from src.models import AgentTurn


class AgentInvocationError(RuntimeError):
    """Raised when a Foundry agent invocation fails."""


def invoke_agent(message: str, settings: Settings) -> AgentTurn:
    """Invoke an already-created Foundry agent through the project OpenAI client."""
    credential = DefaultAzureCredential()

    try:
        with credential:
            project_client = AIProjectClient(
                endpoint=settings.foundry_project_endpoint,
                credential=credential,
            )
            with project_client:
                openai_client = project_client.get_openai_client()
                request: dict[str, object] = {
                    "input": message,
                    "extra_body": {
                        "agent_reference": {
                            "name": settings.foundry_agent_name,
                            "type": "agent_reference",
                        }
                    },
                }

                try:
                    response = openai_client.responses.create(**request)
                except Exception as api_exc:  # noqa: BLE001
                    if _is_content_filter_error(api_exc):
                        return AgentTurn(
                            guardrail_triggered=True,
                            guardrail_reason=str(api_exc),
                            status="incomplete",
                        )
                    raise
                return AgentTurn(
                    response_id=getattr(response, "id", ""),
                    raw_content=_extract_output_text(response),
                    status=getattr(response, "status", "completed") or "completed",
                )
    except Exception as exc:  # noqa: BLE001
        raise AgentInvocationError(str(exc)) from exc


def _extract_output_text(response: object) -> str:
    output_text = getattr(response, "output_text", None)
    if output_text:
        return str(output_text)

    output = getattr(response, "output", None)
    if not isinstance(output, Iterable):
        return ""

    text_chunks: list[str] = []
    for item in output:
        content = getattr(item, "content", None)
        if not isinstance(content, Iterable):
            continue
        for part in content:
            text_value = getattr(part, "text", None)
            if text_value:
                text_chunks.append(str(text_value))

    return "\n".join(chunk for chunk in text_chunks if chunk)


def _is_content_filter_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code and "content_filter" in str(code).lower():
        return True
    return "content_filter" in str(exc).lower()



