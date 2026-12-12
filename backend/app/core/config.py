from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="REMOBS_",
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "remobs-inventario"
    app_version: str = "0.1.0"
    environment: str = "dev"
    debug: bool = True

    database_url: str = "sqlite+aiosqlite:///./remobs-inventario.sqlite"
    database_schema: str = ""
    database_ssl: str = ""

    jwt_secret: str = ""
    jwt_issuer: str = "remobs-users"
    jwt_audience: str = "remobs-api"

    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    request_id_header: str = "X-Request-ID"

    storage_backend: str = "local"
    storage_local_path: str = str(BASE_DIR / "storage" / "files")
    storage_max_bytes: int = 15 * 1024 * 1024
    storage_s3_bucket: str = "inventario-remobs"
    storage_s3_region: str = "sa-east-1"
    storage_s3_prefix: str = "remobs-inventario"

    # Leitura de nota fiscal por modelo de visão no Bedrock (conta de IA, acesso via role entre contas).
    invoice_ai_model_id: str = "qwen.qwen3-vl-235b-a22b"
    invoice_ai_region: str = "sa-east-1"
    invoice_ai_role_arn: str = ""

    # API externa de plataformas: sem valor padrão; a prévia responde 503 enquanto faltar um dos dois.
    pnboia_token: str = ""
    pnboia_base_url: str = ""

    @model_validator(mode="after")
    def _require_jwt_secret(self) -> "Settings":
        # shortcut: sem tamanho mínimo, exigir 32 caracteres depois da troca da chave em produção
        if not self.jwt_secret.strip():
            if self.environment.strip().lower() not in {"dev", "test"}:
                raise ValueError("REMOBS_JWT_SECRET é obrigatória fora dos ambientes dev e test.")
            self.jwt_secret = secrets.token_urlsafe(32)
            logger.warning(
                "REMOBS_JWT_SECRET não foi definida: chave aleatória gerada; tokens emitidos por outro serviço não serão aceitos."
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_ssl_required(self) -> bool:
        return self.database_ssl.strip().lower() in {"1", "true", "yes", "require", "required"}

    @property
    def storage_backend_normalized(self) -> str:
        return (self.storage_backend or "local").strip().lower()

    @property
    def storage_s3_prefix_normalized(self) -> str:
        prefix = (self.storage_s3_prefix or "").strip().strip("/")
        return f"{prefix}/" if prefix else ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
