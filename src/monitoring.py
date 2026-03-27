from __future__ import annotations

import time
import uuid

from src.agent_client import invoke_agent
from src.config import Settings, get_settings
from src.models import AgentTurn, MonitoredInvocationResult
from src.telemetry import emit_invocation_result, setup_telemetry


def monitor_agent_message(
    message: str,
    settings: Settings | None = None,
) -> MonitoredInvocationResult:
    active_settings = settings or get_settings()
    setup_telemetry(active_settings)

    correlation_id = str(uuid.uuid4())
    started_at = time.perf_counter()

    try:
        turn: AgentTurn = invoke_agent(message, active_settings)
        result = MonitoredInvocationResult(
            correlation_id=correlation_id,
            agent_name=active_settings.foundry_agent_name,
            user_message=message,
            assistant_message=turn.raw_content,
            latency_ms=(time.perf_counter() - started_at) * 1000,
            status=turn.status,
            success=True,
            response_id=turn.response_id,
            guardrail_triggered=turn.guardrail_triggered,
            guardrail_reason=turn.guardrail_reason,
        )
    except Exception as exc:  # noqa: BLE001
        result = MonitoredInvocationResult(
            correlation_id=correlation_id,
            agent_name=active_settings.foundry_agent_name,
            user_message=message,
            latency_ms=(time.perf_counter() - started_at) * 1000,
            status="failed",
            success=False,
            error=str(exc),
        )

    if result.guardrail_triggered:
        emit_invocation_result(result)
    return result
