from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Orbit Labs Helpdesk API"
    database_url: str = "sqlite:///./data/orbit_helpdesk.db"
    jwt_secret: str = "replace-this-with-a-long-random-secret"
    api_keys: str = "orbit-dev-key"
    access_token_minutes: int = 30
    max_upload_mb: int = 5
    upload_dir: str = "uploads"
    rate_limit_per_minute: int = 30

    # Provider reliability (Module 8: timeouts + retries)
    provider_timeout_seconds: float = 2.0      # hard limit for ONE provider attempt
    provider_max_retries: int = 2              # retries after the first attempt (3 attempts total)
    provider_backoff_base_seconds: float = 0.2  # delay before retry n is base * 2**(n-1), plus jitter
    provider_backoff_max_seconds: float = 2.0
    # Demo only: off | slow | flaky | down. Lets you show 504/503/recovery in Swagger UI.
    provider_fault_mode: str = "off"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_api_keys(self) -> set[str]:
        return {item.strip() for item in self.api_keys.split(",") if item.strip()}


settings = Settings()
