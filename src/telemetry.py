from __future__ import annotations

import logging

from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
from opentelemetry import trace
from opentelemetry.trace import SpanKind
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from src.config import Settings
from src.models import MonitoredInvocationResult

_LOGGER = logging.getLogger(__name__)
_TELEMETRY_READY = False
_tracer = None
_trace_provider = None


def setup_telemetry(settings: Settings) -> None:
    global _TELEMETRY_READY, _tracer, _trace_provider
    if _TELEMETRY_READY:
        return

    resource = Resource.create({"service.name": settings.telemetry_service_name})
    existing = trace.get_tracer_provider()

    if hasattr(existing, "add_span_processor"):
        # Reuse a real SDK provider already installed in the process.
        provider = existing
    else:
        # The global provider is still the default ProxyTracerProvider.
        # Install a real provider before creating the Azure exporter so export
        # runs with an SDK provider that has a resource.
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)

    if settings.applicationinsights_connection_string:
        exporter = AzureMonitorTraceExporter(
            connection_string=settings.applicationinsights_connection_string
        )
        processor = SimpleSpanProcessor(exporter)
    else:
        _LOGGER.warning(
            "APPLICATIONINSIGHTS_CONNECTION_STRING is not set; spans will only go to console."
        )
        processor = SimpleSpanProcessor(ConsoleSpanExporter())

    provider.add_span_processor(processor)
    _trace_provider = provider
    _tracer = trace.get_tracer("pii-monitoring")

    _TELEMETRY_READY = True


def emit_invocation_result(result: MonitoredInvocationResult) -> None:
    tracer = _tracer or trace.get_tracer("pii-monitoring")
    with tracer.start_as_current_span("foundry.agent.invoke", kind=SpanKind.SERVER) as span:
        span.set_attribute("correlation_id", result.correlation_id)
        span.set_attribute("agent_name", result.agent_name)
        span.set_attribute("latency_ms", result.latency_ms)
        span.set_attribute("success", result.success)
        span.set_attribute("status", result.status)
        span.set_attribute("guardrail_triggered", result.guardrail_triggered)
        span.set_attribute("user_message_length", len(result.user_message))
        span.set_attribute("assistant_message_length", len(result.assistant_message))
        if result.response_id:
            span.set_attribute("response_id", result.response_id)
        if result.guardrail_reason:
            span.set_attribute("guardrail_reason", result.guardrail_reason)
        if result.error:
            span.set_attribute("error", result.error)

    provider = _trace_provider or trace.get_tracer_provider()
    if hasattr(provider, "force_flush"):
        provider.force_flush()

    _LOGGER.info(
        "Monitored invocation recorded. correlation_id=%s success=%s latency_ms=%.2f",
        result.correlation_id,
        result.success,
        result.latency_ms,
    )
