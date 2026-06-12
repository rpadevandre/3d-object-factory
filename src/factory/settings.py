"""Configuracion central: variables de entorno + YAMLs de config/."""
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Infraestructura
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "factory_db"
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"

    # Almacenamiento
    assets_root: Path = Path("./data/factory")

    # LLM
    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-4-20250514"
    llm_model_cheap: str = "claude-haiku-4-5-20251001"

    # Generacion 3D
    meshy_api_key: str = ""
    tripo_api_key: str = ""
    generation_provider: str = "mock"  # mock | meshy | tripo

    # Marketplaces
    sketchfab_api_token: str = ""
    cgtrader_api_key: str = ""
    publish_mode: str = "dry_run"  # dry_run | live

    # Presupuesto / gates
    daily_budget_usd: float = 10.0
    human_gate_publish: bool = True


def load_yaml(name: str) -> dict:
    path = CONFIG_DIR / name
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_ops_config() -> dict:
    return load_yaml("settings.yaml")


def get_strategy() -> dict:
    """La estrategia puede cambiar en runtime (la reescribe el LearningAgent): sin cache."""
    return load_yaml("strategy.yaml")


@lru_cache
def get_channels_config() -> dict:
    return load_yaml("channels.yaml")
