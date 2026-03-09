from __future__ import annotations

import asyncio
from pathlib import Path

import chainlit as cl
from chainlit.cli import run_chainlit

from src.config import get_settings
from src.monitoring import monitor_agent_message


@cl.on_chat_start
async def on_chat_start() -> None:
    settings = get_settings()
    await cl.Message(content=settings.chainlit_welcome_message).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    settings = get_settings()

    async with cl.Step(name="Invoke Foundry agent", type="tool") as step:
        step.input = message.content
        result = await asyncio.to_thread(monitor_agent_message, message.content, settings)
        step.output = {
            "correlation_id": result.correlation_id,
            "status": result.status,
            "latency_ms": round(result.latency_ms, 2),
        }

    if not result.success:
        await cl.ErrorMessage(
            content=(
                f"**Agent invocation failed**\n\n"
                f"Correlation ID: `{result.correlation_id}`\n"
                f"Error: {result.error}"
            ),
        ).send()
        return

    if result.guardrail_triggered:
        await cl.Message(
            author="🚨 Monitor",
            content=(
                f"**Guardrail triggered**\n\n"
                f"Correlation ID: `{result.correlation_id}`\n"
                f"Reason: {result.guardrail_reason}"
            ),
        ).send()

    details = (
        f"\n\nCorrelation ID: `{result.correlation_id}`"
        f"\nLatency: {result.latency_ms:.0f} ms"
    )
    await cl.Message(content=f"{result.assistant_message}{details}").send()


if __name__ == "__main__":
    run_chainlit(str(Path(__file__).resolve()))