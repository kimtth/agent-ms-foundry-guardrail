# Agent MS Foundry Guardrail PII Monitoring

Monitors a Microsoft Foundry agent for guardrail triggers.🔐 Invokes the agent via `AIProjectClient`, emits an OpenTelemetry span to Azure Application Insights **only when a guardrail fires**, and surfaces the event in the Chainlit UI. 

## How it works

```
User message
  └─► Foundry agent (AIProjectClient → OpenAI responses API)
        ├─ guardrail triggered? ─► Open Telemetry → Application Insights
        └─ clean response       ─► reply shown, no telemetry emitted
```

Guardrails are configured on the agent in Microsoft Foundry. This app only observes and records when they fire.

## Setup

**Prerequisites:** Python 3.13, [uv](https://github.com/astral-sh/uv), an existing Foundry agent with an RAI policy assigned.

```bash
uv sync
cp .env.example .env
# edit .env
```

### Environment variables

| Variable | Description |
|---|---|
| `FOUNDRY_PROJECT_ENDPOINT` | AI Foundry project endpoint URL |
| `FOUNDRY_AGENT_NAME` | Name of the agent in Foundry |
| `FOUNDRY_MODEL_DEPLOYMENT_NAME` | Optional deployment name |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | App Insights connection string (omit for console-only) |

## Run

```bash
# Chainlit UI
uv run chainlit run chainlit_app.py -w

# Inspect live guardrail policy
python guardrail_config.py
```

## Telemetry

A `foundry.agent.invoke` span is written to Application Insights **only on guardrail trigger**. Each span carries:

| Attribute | Value |
|---|---|
| `correlation_id` | UUID linking UI event and span |
| `guardrail_triggered` | `true` |
| `guardrail_reason` | reason string from the API |
| `agent_name`, `status`, `latency_ms` | run metadata |
| `user_message_length`, `assistant_message_length` | lengths only — no raw content |

Query spans in **Application Insights > Logs** using [kusto/foundry-agent-telemetry.kql](kusto/foundry-agent-telemetry.kql).

## Testing guardrails

See [GUARDRAIL_TEST_SCRIPT.md](GUARDRAIL_TEST_SCRIPT.md) for 18 test cases covering all enabled and disabled filters, with expected outcomes and a KQL verification query.
