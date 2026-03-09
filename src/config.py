from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    foundry_project_endpoint: str
    foundry_agent_name: str
    foundry_model_deployment_name: str | None = None
    applicationinsights_connection_string: str | None = None
    telemetry_service_name: str = "pii-monitoring"
    chainlit_welcome_message: str = (
        "Ask the Foundry agent anything. This sample logs latency and run status to "
        "Azure Monitor."
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
