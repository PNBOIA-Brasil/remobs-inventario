"""Contrato do segredo de assinatura de token (`jwt_secret`).

- Nenhum valor padrão fixo no código de configuração.
- Fora dos ambientes `dev` e `test`, a configuração não carrega sem `REMOBS_JWT_SECRET`.
- Em `dev` e `test`, sem a variável, gera um valor aleatório a cada carga.
- Com a variável, usa o valor dela.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[1]
VAR = "REMOBS_JWT_SECRET"
ENV = "REMOBS_ENVIRONMENT"
OLD_DEFAULT = "CHANGE_ME_IN_PROD"
FORA_DE_DEV = ["prod", "production", "staging", "homolog"]


def _load(monkeypatch: pytest.MonkeyPatch, *, environment: str | None, secret: str | None = None) -> Settings:
    monkeypatch.delenv(VAR, raising=False)
    monkeypatch.delenv(ENV, raising=False)
    if environment is not None:
        monkeypatch.setenv(ENV, environment)
    if secret is not None:
        monkeypatch.setenv(VAR, secret)
    return Settings(_env_file=None)


def test_campo_sem_valor_padrao_fixo() -> None:
    default = Settings.model_fields["jwt_secret"].default
    assert not (isinstance(default, str) and default), "jwt_secret não pode ter valor padrão fixo"


def test_codigo_nao_contem_o_valor_padrao_antigo() -> None:
    achados = []
    for pasta in ("app", "scripts", "alembic"):
        for arquivo in (BACKEND_DIR / pasta).rglob("*.py"):
            for numero, linha in enumerate(arquivo.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if OLD_DEFAULT in linha:
                    achados.append(f"{arquivo.relative_to(BACKEND_DIR).as_posix()}:{numero}")
    assert achados == []


@pytest.mark.parametrize("environment", FORA_DE_DEV)
def test_fora_de_dev_e_test_sem_variavel_nao_carrega(monkeypatch: pytest.MonkeyPatch, environment: str) -> None:
    with pytest.raises((ValueError, RuntimeError)) as erro:
        _load(monkeypatch, environment=environment)
    assert VAR.lower() in str(erro.value).lower() or "jwt_secret" in str(erro.value).lower()


def test_fora_de_dev_e_test_variavel_vazia_nao_carrega(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises((ValueError, RuntimeError)):
        _load(monkeypatch, environment="prod", secret="")


@pytest.mark.parametrize("environment", ["dev", "test", None])
def test_dev_e_test_sem_variavel_geram_valor_aleatorio(monkeypatch: pytest.MonkeyPatch, environment: str | None) -> None:
    primeiro = _load(monkeypatch, environment=environment).jwt_secret
    segundo = _load(monkeypatch, environment=environment).jwt_secret
    assert isinstance(primeiro, str) and len(primeiro) >= 32
    assert isinstance(segundo, str) and len(segundo) >= 32
    assert primeiro != segundo
    assert OLD_DEFAULT not in (primeiro, segundo)


@pytest.mark.parametrize("environment", ["prod", "dev", "test"])
def test_com_variavel_usa_o_valor_dela(monkeypatch: pytest.MonkeyPatch, environment: str) -> None:
    valor = "valor-da-variavel-so-para-o-teste-0123456789"
    assert _load(monkeypatch, environment=environment, secret=valor).jwt_secret == valor


def _importar_configuracao(**extra: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("REMOBS_")}
    env.update(extra)
    return subprocess.run(
        [sys.executable, "-c", "import app.core.config"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_importar_a_configuracao_fora_de_dev_sem_variavel_falha() -> None:
    resultado = _importar_configuracao(**{ENV: "prod"})
    assert resultado.returncode != 0
    assert "jwt_secret" in resultado.stderr.lower() or VAR.lower() in resultado.stderr.lower()


def test_importar_a_configuracao_em_dev_sem_variavel_funciona() -> None:
    resultado = _importar_configuracao(**{ENV: "dev"})
    assert resultado.returncode == 0, resultado.stderr[-300:]
