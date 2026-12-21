"""Configuration du simulateur SIH tiers chargée depuis `.env` / `../.env`."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class SimulatorSettings(BaseSettings):
    """Paramètres de connexion à OpenHIM Router et du récepteur sortant."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openhim_router_url: str = "http://localhost:5001"
    openhim_client_id: str = "external-ehr"
    openhim_client_password: str = "external-ehr-dev-secret"  # pragma: allowlist secret  # noqa: S105
    simulator_source_urn: str = "urn:client:openmrs-simulator"
    internal_app_source_urn: str = "urn:app:clinical-manager"
    simulator_port: int = 8090


@lru_cache
def get_simulator_settings() -> SimulatorSettings:
    """Retourne la configuration mise en cache du simulateur."""
    return SimulatorSettings()
