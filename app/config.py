from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Orbit Labs Helpdesk API"
    database_url: str = "sqlite:///./data/orbit_helpdesk.db"
    jwt_secret: str = "replace-this-with-a-long-random-secret"
    api_keys: str = "orbit-dev-key"
    access_token_minutes: int = 30
    max_upload_mb: int = 5
    rate_limit_per_minute: int = 30
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_api_keys(self) -> set[str]:
        return {item.strip() for item in self.api_keys.split(",") if item.strip()}

settings = Settings()
