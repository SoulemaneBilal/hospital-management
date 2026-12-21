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

    openhim_api_url: str = "https://localhost:8081"
    openhim_router_url: str = "http://localhost:5001"
    openhim_internal_router_url: str = "http://openhim-core:5001"
    openhim_verify_ssl: bool = False
    openhim_root_email: str = "root@openhim.org"
    openhim_root_password: str = "openhim-password"  # pragma: allowlist secret  # noqa: S105
    openhim_client_id: str = "external-ehr"
    openhim_client_password: str = "external-ehr-dev-secret"  # pragma: allowlist secret  # noqa: S105
    openhim_hapi_client_id: str = "hapi-subscription"
    openhim_hapi_client_password: str = "hapi-sub-dev-secret"  # pragma: allowlist secret  # noqa: S105
    backend_webhook_internal_url: str = "http://host.docker.internal:8000/api/v1/webhooks/fhir"
    simulator_host_internal: str = "host.docker.internal"
    simulator_port: int = 8090


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance mise en cache des paramètres."""
    return Settings()
