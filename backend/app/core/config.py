"""Configuration applicative chargée via pydantic-settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres de configuration du backend FastAPI."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HMS Clinical Resource Manager"
    database_url: str
    fhir_base_url: str = "http://localhost:8080/fhir"
    fhir_source_urn: str = "urn:app:clinical-manager"
    fhir_webhook_secret: str = "change-me"  # noqa: S105

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    cors_origins: list[str] = ["http://localhost:5173"]
    demo_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance mise en cache des paramètres."""
    return Settings()
