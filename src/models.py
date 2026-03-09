from __future__ import annotations

from pydantic import BaseModel, Field


class AgentTurn(BaseModel):
    response_id: str = ""
    raw_content: str = ""
    status: str = "completed"
    guardrail_triggered: bool = False
    guardrail_reason: str | None = None


class MonitoredInvocationResult(BaseModel):
    correlation_id: str
    agent_name: str
    user_message: str
    assistant_message: str = ""
    latency_ms: float = Field(default=0.0, ge=0)
    status: str = "completed"
    success: bool = True
    response_id: str = ""
    guardrail_triggered: bool = False
    guardrail_reason: str | None = None
    error: str | None = None
