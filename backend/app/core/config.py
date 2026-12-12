from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "BYTEFORGE API"
    app_env: str = "development"
    database_path: str = str(BASE_DIR / "data" / "byteforge.db")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    auth_secret_key: str = "byteforge-dev-secret-change-in-production"
    auth_token_ttl_minutes: int = 480
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 300
    imd_api_key: str = ""
    live_weather_cache_ttl_seconds: int = 300

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_database_path(self) -> Path:
        """Return an absolute Path for the configured SQLite database file."""
        path = Path(self.database_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        return path

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
