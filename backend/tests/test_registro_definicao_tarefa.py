"""Contrato do script que registra a nova revisão da definição de tarefa.

Interface exercitada (sem rede, sem AWS):
- `build_payload(task_definition, image, *, task_role_arn, s3_bucket, s3_region, s3_prefix, enable_s3,
  extra_environment=None) -> dict`  (função pura; `ValueError` quando recusa)
- `main()` lê `sys.argv`; chama o AWS só por `run_aws(args, *, profile, region)`.
"""

from __future__ import annotations

import copy
import json
import logging
import sys
from pathlib import Path

import pytest

from scripts import register_inventory_task_definition as reg

IMAGEM = "registry.invalid/remobs-inventario-backend:2026-12-12-abc1234"
VALOR_SENSIVEL = "valor-que-nao-pode-aparecer-em-aviso"
JWT_NA_ORIGEM = "valor-existente-na-origem-0123456789"


def _origem() -> dict:
    container = {
        "name": "backend",
        "image": "registry.invalid/remobs-inventario-backend:antiga",
        "essential": True,
        "portMappings": [{"containerPort": 8000, "protocol": "tcp"}],
        "environment": [
            {"name": "REMOBS_ENVIRONMENT", "value": "prod"},
            {"name": "REMOBS_JWT_SECRET", "value": JWT_NA_ORIGEM},
            {"name": "REMOBS_STORAGE_BACKEND", "value": "s3"},
        ],
        "secrets": [{"name": "REMOBS_PNBOIA_TOKEN", "valueFrom": "arn:aws:secretsmanager:sa-east-1:000000000000:secret:x"}],
        "healthCheck": {"command": ["CMD-SHELL", "curl -f http://localhost:8000/healthz || exit 1"], "interval": 30, "retries": 3},
        "command": ["uvicorn", "app.main:app", "--host", "0.0.0.0"],
        "logConfiguration": {"logDriver": "awslogs", "options": {"awslogs-group": "/ecs/x"}},
        "ulimits": [{"name": "nofile", "softLimit": 4096, "hardLimit": 4096}],
        "dockerLabels": {"projeto": "inventario"},
    }
    return {
        "taskDefinition": {
            "family": "remobs-inventario-backend",
            "networkMode": "awsvpc",
            "executionRoleArn": "arn:aws:iam::000000000000:role/exec",
            "taskRoleArn": "arn:aws:iam::000000000000:role/task",
            "requiresCompatibilities": ["FARGATE"],
            "cpu": "512",
            "memory": "1024",
            "containerDefinitions": [container],
        }
    }


def _montar(origem: dict | None = None, image: str = IMAGEM, **extra) -> dict:
    params = dict(task_role_arn=None, s3_bucket="bucket", s3_region="sa-east-1", s3_prefix="prefixo", enable_s3=False)
    params.update(extra)
    return reg.build_payload(copy.deepcopy(origem or _origem()), image, **params)


def _env(container: dict) -> dict[str, str]:
    return {item["name"]: item.get("value") for item in container["environment"]}


def test_secrets_healthcheck_e_command_sobrevivem() -> None:
    origem = _origem()
    novo = _montar(origem)["containerDefinitions"][0]
    antigo = origem["taskDefinition"]["containerDefinitions"][0]
    for chave in ("secrets", "healthCheck", "command"):
        assert novo.get(chave) == antigo[chave], chave


def test_conteiner_inteiro_e_copiado_so_imagem_e_ambiente_podem_mudar() -> None:
    origem = _origem()
    novo = _montar(origem)["containerDefinitions"][0]
    antigo = origem["taskDefinition"]["containerDefinitions"][0]
    sem = lambda c: {k: v for k, v in c.items() if k not in {"image", "environment"}}  # noqa: E731
    assert sem(novo) == sem(antigo)


def test_imagem_e_trocada_e_variaveis_existentes_seguem() -> None:
    origem = _origem()
    novo = _montar(origem)["containerDefinitions"][0]
    assert novo["image"] == IMAGEM
    env_antigo = _env(origem["taskDefinition"]["containerDefinitions"][0])
    env_novo = _env(novo)
    for nome, valor in env_antigo.items():
        assert env_novo[nome] == valor, nome


def test_armazenamento_s3_continua_configuravel() -> None:
    novo = _montar(enable_s3=True)["containerDefinitions"][0]
    env = _env(novo)
    assert env["REMOBS_STORAGE_BACKEND"] == "s3"
    assert env["REMOBS_STORAGE_S3_BUCKET"] == "bucket"
    assert env["REMOBS_STORAGE_S3_PREFIX"] == "prefixo"
    assert env["REMOBS_DATABASE_SSL"] == "require"


def test_variavel_nao_sensivel_pedida_entra_no_ambiente() -> None:
    novo = _montar(extra_environment={"REMOBS_PNBOIA_BASE_URL": "http://api-falsa.invalid"})["containerDefinitions"][0]
    assert _env(novo)["REMOBS_PNBOIA_BASE_URL"] == "http://api-falsa.invalid"


@pytest.mark.parametrize("nome", ["REMOBS_PNBOIA_TOKEN", "DB_PASSWORD", "APP_SECRET", "AWS_ACCESS_KEY_ID", "REMOBS_API_KEY"])
def test_recusa_variavel_sensivel_nova(nome: str) -> None:
    with pytest.raises(ValueError) as erro:
        _montar(extra_environment={nome: VALOR_SENSIVEL})
    assert nome in str(erro.value)
    assert VALOR_SENSIVEL not in str(erro.value)


def test_recusa_alterar_variavel_sensivel_existente() -> None:
    with pytest.raises(ValueError) as erro:
        _montar(extra_environment={"REMOBS_JWT_SECRET": VALOR_SENSIVEL})
    assert VALOR_SENSIVEL not in str(erro.value)


def test_variavel_sensivel_ja_existente_passa_com_aviso(recwarn, caplog, capsys) -> None:
    caplog.set_level(logging.WARNING)
    novo = _montar()["containerDefinitions"][0]
    assert _env(novo)["REMOBS_JWT_SECRET"] == JWT_NA_ORIGEM
    saida = capsys.readouterr()
    avisos = " ".join([*(str(w.message) for w in recwarn.list), caplog.text, saida.out, saida.err])
    assert "REMOBS_JWT_SECRET" in avisos
    assert JWT_NA_ORIGEM not in avisos


@pytest.mark.parametrize(
    "imagem",
    [
        "registry.invalid/remobs-inventario-backend:latest",
        "registry.invalid/remobs-inventario-backend:LATEST",
        "registry.invalid/remobs-inventario-backend",
        "localhost:5000/remobs-inventario-backend",
        "",
    ],
)
def test_recusa_imagem_sem_etiqueta_fixa(imagem: str) -> None:
    with pytest.raises(ValueError):
        _montar(image=imagem)


def test_aceita_imagem_com_etiqueta_fixa() -> None:
    assert _montar(image="localhost:5000/remobs-inventario-backend:1.2.3")["containerDefinitions"][0]["image"].endswith(":1.2.3")


class _AwsFalso:
    """Substitui `run_aws`: devolve a origem na leitura e guarda o que seria registrado."""

    def __init__(self) -> None:
        self.perfis: list[str] = []
        self.registrado: dict | None = None

    def __call__(self, args: list[str], *, profile: str, region: str):
        self.perfis.append(profile)
        if "describe-task-definition" in args:
            return _origem()
        arquivo = next(a for a in args if a.startswith("file://"))[len("file://"):]
        self.registrado = json.loads(Path(arquivo).read_text(encoding="utf-8"))
        return {"taskDefinition": {"taskDefinitionArn": "arn:aws:ecs:sa-east-1:000000000000:task-definition/x:2"}}


def _rodar(monkeypatch: pytest.MonkeyPatch, *argumentos: str) -> _AwsFalso:
    aws = _AwsFalso()
    monkeypatch.setattr(reg, "run_aws", aws)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setattr(sys, "argv", ["register_inventory_task_definition.py", *argumentos])
    reg.main()
    return aws


def test_execucao_completa_registra_o_conteiner_inteiro(monkeypatch: pytest.MonkeyPatch) -> None:
    aws = _rodar(monkeypatch, "--profile", "perfil-explicito", "--image", IMAGEM)
    assert aws.perfis and set(aws.perfis) == {"perfil-explicito"}
    container = aws.registrado["containerDefinitions"][0]
    antigo = _origem()["taskDefinition"]["containerDefinitions"][0]
    assert container["image"] == IMAGEM
    for chave in ("secrets", "healthCheck", "command"):
        assert container.get(chave) == antigo[chave], chave


def test_execucao_sem_perfil_explicito_e_recusada(monkeypatch: pytest.MonkeyPatch) -> None:
    aws = _AwsFalso()
    monkeypatch.setattr(reg, "run_aws", aws)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setattr(sys, "argv", ["register_inventory_task_definition.py", "--image", IMAGEM])
    with pytest.raises((SystemExit, ValueError)):
        reg.main()
    assert aws.perfis == []


@pytest.mark.parametrize("argumentos", [(), ("--image", "registry.invalid/x:latest"), ("--image", "registry.invalid/x")])
def test_execucao_com_imagem_ausente_ou_sem_etiqueta_fixa_e_recusada(monkeypatch: pytest.MonkeyPatch, argumentos: tuple) -> None:
    aws = _AwsFalso()
    monkeypatch.setattr(reg, "run_aws", aws)
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setattr(sys, "argv", ["register_inventory_task_definition.py", "--profile", "perfil-explicito", *argumentos])
    with pytest.raises((SystemExit, ValueError)):
        reg.main()
    assert aws.registrado is None
