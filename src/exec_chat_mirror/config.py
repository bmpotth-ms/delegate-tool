"""Configuration loader using pydantic-settings (reads from .env file)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Azure AD App Registration
    tenant_id: str
    client_id: str
    client_secret: str

    # Executive and EA user principal names
    executive_upn: str
    ea_upn: str

    # Poll interval in seconds
    poll_interval_seconds: int = 60

    # Directory to persist cursor state
    state_dir: str = "./state"


def load_settings() -> Settings:
    return Settings()