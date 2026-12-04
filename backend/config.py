"""CAMPUS NEXUS — Central Configuration & Hardware Detection."""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import Literal
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import torch

ROOT_DIR = Path(__file__).resolve().parents[1]
LEGACY_WEBAPP_DIR = ROOT_DIR / "GitHub_WebApp"


def _load_or_create_jwt_secret() -> str:
    secret_file = ROOT_DIR / ".local" / "nexus_jwt.key"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        val = secret_file.read_text(encoding="utf8").strip()
        if len(val) >= 32:
            return val
    token = secrets.token_hex(32)
    secret_file.write_text(token, encoding="utf8")
    return token


class NexusSettings(BaseSettings):
    """Runtime settings supporting CPU baseline, RTX 4070 CUDA, SQLite, or PostgreSQL."""

    model_config = SettingsConfigDict(env_prefix="NEXUS_", env_file=".env", extra="ignore")

    app_name: str = "CAMPUS NEXUS"
    api_version: str = "v1"
    environment: Literal["development", "test", "production"] = "development"

    # Storage (SQLite zero-config default on Windows; PostgreSQL supported via NEXUS_DATABASE_URL)
    database_url: str = f"sqlite:///{(ROOT_DIR / 'data' / 'nexus' / 'campus_nexus.db').as_posix()}"
    duckdb_path: Path = ROOT_DIR / "data" / "nexus" / "analytics.duckdb"
    parquet_dir: Path = ROOT_DIR / "data" / "nexus" / "parquet"
    model_registry_dir: Path = ROOT_DIR / "model_registry"
    mlflow_tracking_uri: str = f"sqlite:///{(ROOT_DIR / 'mlruns' / 'mlflow.db').as_posix()}"
    reports_dir: Path = ROOT_DIR / "reports" / "generated"

    # Security & Safety
    jwt_secret: str = Field(default_factory=_load_or_create_jwt_secret)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    rate_limit_per_minute: int = 240
    max_upload_bytes: int = 5_000_000
    physical_control_enabled: bool = False  # Hard-disabled by default per safety mandate

    # Real-time Telemetry & MQTT
    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    mqtt_enabled: bool = True
    telemetry_interval_seconds: float = 2.0
    simulation_speed: float = 1.0

    # Local LLM (Ollama / llama.cpp OpenAI-compatible)
    llm_provider: Literal["ollama", "llamacpp", "none"] = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    llamacpp_url: str = "http://127.0.0.1:8080"
    llm_model: str = "qwen3:4b"
    embedding_model: str = "nomic-embed-text"
    llm_timeout_seconds: float = 12.0

    # Compute Device
    device_mode: Literal["auto", "cpu", "cuda"] = "auto"

    # CORS
    cors_origins: str = "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:8501"

    def resolved_device(self) -> str:
        if self.device_mode == "cpu":
            return "cpu"
        if self.device_mode == "cuda":
            return "cuda" if torch.cuda.is_available() else "cpu"
        return "cuda" if torch.cuda.is_available() else "cpu"


@lru_cache
def get_settings() -> NexusSettings:
    s = NexusSettings()
    (ROOT_DIR / "data" / "nexus").mkdir(parents=True, exist_ok=True)
    s.parquet_dir.mkdir(parents=True, exist_ok=True)
    s.model_registry_dir.mkdir(parents=True, exist_ok=True)
    s.reports_dir.mkdir(parents=True, exist_ok=True)
    (ROOT_DIR / "mlruns").mkdir(parents=True, exist_ok=True)
    return s
