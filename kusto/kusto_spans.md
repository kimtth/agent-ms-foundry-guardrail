# OpenTelemetry Span Storage In Azure Monitor

OpenTelemetry-based telemetry is not always stored in `AppDependencies`.

For Azure Monitor Application Insights, the destination table depends on the span kind and on whether the telemetry is a span or a log-style trace:

- `SpanKind.INTERNAL`, `SpanKind.CLIENT`, and `SpanKind.PRODUCER` are exported as dependency telemetry and typically appear in `AppDependencies`.
- `SpanKind.SERVER` and `SpanKind.CONSUMER` are exported as request telemetry and typically appear in `AppRequests`.
- Log or trace messages are not span records. They appear in `AppTraces`.

## What This Repo Does Today

In this project, [src/telemetry.py](../src/telemetry.py) emits the `foundry.agent.invoke` span by calling `start_as_current_span("foundry.agent.invoke")` without specifying a span kind.

That means OpenTelemetry uses the default kind: `SpanKind.INTERNAL`.

Because of that, the current `foundry.agent.invoke` span is exported to Azure Monitor as dependency telemetry and should be queried from `AppDependencies`.

## Practical Query Rule

Use `AppDependencies` for the current implementation in this repo.

If the code later changes to create a `SpanKind.SERVER` or `SpanKind.CONSUMER` span instead, the query would need to move to `AppRequests`.

In this repo, your current span does go to AppDependencies, because telemetry.py:42 creates the span with start_as_current_span and does not specify a kind. In OpenTelemetry, that defaults to INTERNAL. The Azure Monitor exporter maps SERVER and CONSUMER spans to request telemetry, but maps INTERNAL, CLIENT, and PRODUCER spans to remote dependency telemetry. You can see that mapping in `_exporter.py`. and the default SpanKind in `__init__.py`.

> .venv\Lib\site-packages\azure\monitor\opentelemetry\exporter\export\trace\_exporter.py

> .venv\Lib\site-packages\opentelemetry\trace\__init__.py