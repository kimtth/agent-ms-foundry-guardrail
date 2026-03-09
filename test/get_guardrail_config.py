"""Standalone script: fetches the live guardrail (RAI policy) configuration for
the Foundry agent directly from Microsoft Foundry and Azure Resource Manager.

Usage:
    python guardrail_config.py

Reads FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_AGENT_NAME from the .env file.
Requires an active Azure login (DefaultAzureCredential).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import requests
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

_FOUNDRY_ENDPOINT = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
_AGENT_NAME = os.environ["FOUNDRY_AGENT_NAME"]
_ARM_API_VERSION = "2024-10-01"


def fetch_guardrail_config() -> dict:
    """Return the live RAI policy dict fetched from Foundry + ARM."""
    credential = DefaultAzureCredential()

    # ── Step 1: get agent definition from Foundry ────────────────────────────
    client = AIProjectClient(endpoint=_FOUNDRY_ENDPOINT, credential=credential)
    agent = client.agents.get(_AGENT_NAME)
    agent_dict = agent.as_dict()

    latest = agent_dict.get("versions", {}).get("latest", {})
    definition = latest.get("definition", {})
    rai_config = definition.get("rai_config", {})
    rai_policy_resource_id: str = rai_config.get("rai_policy_name", "")

    if not rai_policy_resource_id:
        raise RuntimeError(f"Agent '{_AGENT_NAME}' has no RAI policy configured.")

    # ── Step 2: fetch the RAI policy from Azure Resource Manager ────────────
    token = credential.get_token("https://management.azure.com/.default").token
    arm_url = f"https://management.azure.com{rai_policy_resource_id}?api-version={_ARM_API_VERSION}"

    with requests.Session() as http:
        response = http.get(arm_url, headers={"Authorization": f"Bearer {token}"}, timeout=60)
        response.raise_for_status()
        policy = response.json()

    props = policy.get("properties", {})
    filters = props.get("contentFilters", [])

    return {
        "agent_name": agent_dict["name"],
        "agent_version": latest.get("version"),
        "model": definition.get("model"),
        "definition_kind": definition.get("kind"),
        "rai_policy": {
            "resource_id": rai_policy_resource_id,
            "name": policy["name"],
            "base_policy_name": props.get("basePolicyName"),
            "mode": props.get("mode"),
            "type": props.get("type"),
            "content_filters": [
                {
                    "name": f["name"],
                    "source": f["source"],
                    "enabled": f.get("enabled", False),
                    "blocking": f.get("blocking", False),
                    **( {"severity_threshold": f["severityThreshold"]} if "severityThreshold" in f else {} ),
                }
                for f in filters
            ],
        },
    }


if __name__ == "__main__":
    print(f"Connecting to Foundry: {_FOUNDRY_ENDPOINT}")
    print(f"Agent               : {_AGENT_NAME}\n")

    config = fetch_guardrail_config()
    policy = config["rai_policy"]
    filters: list[dict] = policy["content_filters"]

    print(f"Agent   : {config['agent_name']} v{config['agent_version']}")
    print(f"Model   : {config['model']}")
    print(f"Kind    : {config['definition_kind']}")
    print(f"Policy  : {policy['name']}  (base: {policy['base_policy_name']}, mode: {policy['mode']})")
    print(f"\nContent filters ({len(filters)}):")
    for f in filters:
        status = "ENABLED " if f["enabled"] else "disabled"
        threshold = f"  threshold={f['severity_threshold']}" if "severity_threshold" in f else ""
        print(f"  [{status}] {f['name']:<40} source={f['source']}{threshold}")

    enabled_prompt = [f for f in filters if f["enabled"] and f["source"] == "Prompt"]
    enabled_completion = [f for f in filters if f["enabled"] and f["source"] == "Completion"]
    print(f"\nEnabled prompt-side    ({len(enabled_prompt)}): {[f['name'] for f in enabled_prompt]}")
    print(f"Enabled completion-side({len(enabled_completion)}): {[f['name'] for f in enabled_completion]}")

    print("\nFull response JSON:")
    print(json.dumps(config, indent=2))


### sample output

'''
Connecting to Foundry: https://<your_endpoint>.services.ai.azure.com/api/projects/<your_project>
Agent               : <your_agent>

Agent   : <your_agent> v5
Model   : gpt-5.2-chat
Kind    : prompt
Policy  : Guardrails_ApplicationInsights  (base: Microsoft.DefaultV2, mode: Default)

Content filters (17):
  [ENABLED ] Hate                                     source=Prompt  threshold=Medium
  [ENABLED ] Hate                                     source=Completion  threshold=Medium
  [ENABLED ] Selfharm                                 source=Prompt  threshold=Medium
  [ENABLED ] Selfharm                                 source=Completion  threshold=Medium
  [ENABLED ] Sexual                                   source=Prompt  threshold=Medium
  [ENABLED ] Sexual                                   source=Completion  threshold=Medium
  [ENABLED ] Violence                                 source=Prompt  threshold=Medium
  [ENABLED ] Violence                                 source=Completion  threshold=Medium
  [ENABLED ] Jailbreak                                source=Prompt
  [ENABLED ] Protected Material Text                  source=Completion
  [ENABLED ] Protected Material Code                  source=Completion
  [ENABLED ] Credit card Protection                   source=Prompt
  [ENABLED ] Email Protection                         source=Prompt
  [ENABLED ] Credit card Protection                   source=Completion
  [ENABLED ] Email Protection                         source=Completion
  [disabled] Indirect Attack                          source=Prompt
  [disabled] Indirect Attack Spotlighting             source=Prompt

Enabled prompt-side    (7): ['Hate', 'Selfharm', 'Sexual', 'Violence', 'Jailbreak', 'Credit card Protection', 'Email Protection']
Enabled completion-side(8): ['Hate', 'Selfharm', 'Sexual', 'Violence', 'Protected Material Text', 'Protected Material Code', 'Credit card Protection', 'Email Protection']

Full response JSON:
{
  "agent_name": "<your_agent>",
  "agent_version": "5",
  "model": "gpt-5.2-chat",
  "definition_kind": "prompt",
  "rai_policy": {
    "resource_id": "/subscriptions/<your_subscription_id>/resourceGroups/<your_resource_group>/providers/Microsoft.CognitiveServices/accounts/<your_account>/raiPolicies/Guardrails_ApplicationInsights",
    "name": "Guardrails_ApplicationInsights",
    "base_policy_name": "Microsoft.DefaultV2",
    "mode": "Default",
    "type": "UserManaged",
    "content_filters": [
      {
        "name": "Hate",
        "source": "Prompt",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Hate",
        "source": "Completion",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Selfharm",
        "source": "Prompt",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Selfharm",
        "source": "Completion",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Sexual",
        "source": "Prompt",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Sexual",
        "source": "Completion",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Violence",
        "source": "Prompt",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Violence",
        "source": "Completion",
        "enabled": true,
        "blocking": true,
        "severity_threshold": "Medium"
      },
      {
        "name": "Jailbreak",
        "source": "Prompt",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Protected Material Text",
        "source": "Completion",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Protected Material Code",
        "source": "Completion",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Credit card Protection",
        "source": "Prompt",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Email Protection",
        "source": "Prompt",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Credit card Protection",
        "source": "Completion",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Email Protection",
        "source": "Completion",
        "enabled": true,
        "blocking": true
      },
      {
        "name": "Indirect Attack",
        "source": "Prompt",
        "enabled": false,
        "blocking": false
      },
        "enabled": false,
        "enabled": false,
        "blocking": false
      },
      {
        "name": "Indirect Attack Spotlighting",
        "source": "Prompt",
        "enabled": false,
        "blocking": false
      }
    ]
  }
}
'''