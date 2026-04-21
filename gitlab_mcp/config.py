"""Configuration loaded from environment variables / .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # GitLab connection
    gitlab_url: str
    gitlab_token: str
    gitlab_ssl_verify: bool = True
    gitlab_timeout: int = 30

    # Our MCP server auth
    mcp_api_key: str

    # Server
    server_host: str = "0.0.0.0"
    server_port: int = 8901
    log_level: str = "INFO"
    public_url: str | None = None


settings = Settings()  # type: ignore[call-arg]
