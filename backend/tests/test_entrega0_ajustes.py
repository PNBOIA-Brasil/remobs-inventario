"""Ajustes de contrato: configuração do segredo, API externa de plataformas e script de registro."""

from __future__ import annotations

import copy
import logging
import urllib.parse

import pytest
from fastapi.testclient import TestClient

# Importados primeiro: definem o ambiente de teste antes de `app.core.config` carregar.
from test_pnboia_configuracao import ADMIN, BASE, TOKEN, _api_externa_falsa, _configurar, client  # noqa: F401,I001
from test_registro_definicao_tarefa import IMAGEM, _AwsFalso, _env, _montar, _origem, _rodar

from app.core.config import Settings  # noqa: E402
from scripts import register_inventory_task_definition as reg  # noqa: E402
import test_sem_literal_de_segredo as varredura  # noqa: E402

ARN_SM = "arn:aws:secretsmanager:sa-east-1:000000000000:secret:novo"
ARN_SSM = "arn:aws:ssm:sa-east-1:000000000000:parameter/novo"
SOMENTE_LEITURA = (
    "taskDefinitionArn", "revision", "status", "requiresAttributes", "compatibilities",
    "registeredAt", "registeredBy", "deregisteredAt",
)


def _carregar(monkeypatch: pytest.MonkeyPatch, **ambiente: str) -> Settings:
    for nome in ("REMOBS_JWT_SECRET", "REMOBS_ENVIRONMENT"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in ambiente.items():
        monkeypatch.setenv(nome, valor)
    return Settings(_env_file=None)


# --- 2 e 3: segredo de assinatura ------------------------------------------------------------

@pytest.mark.parametrize("valor", ["   ", "\t", " \t "])
def test_segredo_em_branco_fora_de_dev_conta_como_ausente(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    with pytest.raises(ValueError):
        _carregar(monkeypatch, REMOBS_ENVIRONMENT="prod", REMOBS_JWT_SECRET=valor)


def test_segredo_em_branco_em_dev_gera_valor_aleatorio(monkeypatch: pytest.MonkeyPatch) -> None:
    carregada = _carregar(monkeypatch, REMOBS_ENVIRONMENT="dev", REMOBS_JWT_SECRET="  ")
    assert len(carregada.jwt_secret) >= 32


def test_geracao_da_chave_aleatoria_registra_um_aviso_sem_o_valor(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    carregada = _carregar(monkeypatch, REMOBS_ENVIRONMENT="dev")
    avisos = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(avisos) == 1
    assert "REMOBS_JWT_SECRET" in avisos[0].getMessage()
    assert carregada.jwt_secret not in caplog.text


def test_com_a_variavel_definida_nao_ha_aviso(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    _carregar(monkeypatch, REMOBS_ENVIRONMENT="dev", REMOBS_JWT_SECRET="valor-definido-so-para-o-teste-0123456789")
    assert caplog.records == []


# --- 4: prévia com valor em branco ----------------------------------------------------------------

@pytest.mark.parametrize("token,base_url", [("   ", BASE), (TOKEN, "  \t "), (" ", " ")])
def test_previa_com_valor_em_branco_responde_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, token: str, base_url: str  # noqa: F811
) -> None:
    chamadas = _api_externa_falsa(monkeypatch, permitida=False)
    _configurar(monkeypatch, token, base_url)
    resposta = client.get("/platforms/pnboia/preview", headers=ADMIN)
    assert resposta.status_code == 503, resposta.text
    assert resposta.json()["error"]["code"] == "pnboia_not_configured"
    assert chamadas == []


def test_previa_usa_os_valores_sem_espacos_nas_pontas(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    chamadas = _api_externa_falsa(monkeypatch)
    _configurar(monkeypatch, f"  {TOKEN} ", f" {BASE}  ")
    assert client.get("/platforms/pnboia/preview", headers=ADMIN).status_code == 200
    assert chamadas
    for url in chamadas:
        assert url.startswith(BASE + "/")
        assert urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("token") == [TOKEN]


# --- 5: --set e --secret-from ------------------------------------------------------------------------

def test_referencia_nova_entra_em_secrets() -> None:
    novo = _montar(secret_refs={"REMOBS_OUTRO_TOKEN": ARN_SM})["containerDefinitions"][0]
    assert {"name": "REMOBS_OUTRO_TOKEN", "valueFrom": ARN_SM} in novo["secrets"]
    assert len(novo["secrets"]) == 2


def test_referencia_existente_e_substituida() -> None:
    novo = _montar(secret_refs={"REMOBS_PNBOIA_TOKEN": ARN_SSM})["containerDefinitions"][0]
    assert novo["secrets"] == [{"name": "REMOBS_PNBOIA_TOKEN", "valueFrom": ARN_SSM}]


def test_referencia_tira_a_variavel_do_ambiente() -> None:
    novo = _montar(secret_refs={"REMOBS_JWT_SECRET": "/exemplo/parametro"})["containerDefinitions"][0]
    assert "REMOBS_JWT_SECRET" not in _env(novo)
    assert {"name": "REMOBS_JWT_SECRET", "valueFrom": "/exemplo/parametro"} in novo["secrets"]


@pytest.mark.parametrize("valor", ["valor-em-claro-0123456789", "arn:aws:s3:::bucket", ""])
def test_valor_que_nao_e_referencia_e_recusado_sem_citar_o_valor(valor: str) -> None:
    with pytest.raises(ValueError) as erro:
        _montar(secret_refs={"REMOBS_PNBOIA_TOKEN": valor})
    assert "REMOBS_PNBOIA_TOKEN" in str(erro.value)
    assert valor not in str(erro.value) or valor == ""


def test_linha_de_comando_set_e_secret_from(monkeypatch: pytest.MonkeyPatch) -> None:
    aws = _rodar(
        monkeypatch, "--profile", "perfil-explicito", "--image", IMAGEM,
        "--set", "REMOBS_PNBOIA_BASE_URL=https://exemplo.invalid",
        "--set", "REMOBS_OUTRA=a=b",
        "--secret-from", "REMOBS_PNBOIA_TOKEN=/exemplo/parametro",
    )
    container = aws.registrado["containerDefinitions"][0]
    assert _env(container)["REMOBS_PNBOIA_BASE_URL"] == "https://exemplo.invalid"
    assert _env(container)["REMOBS_OUTRA"] == "a=b"
    assert {"name": "REMOBS_PNBOIA_TOKEN", "valueFrom": "/exemplo/parametro"} in container["secrets"]


def test_linha_de_comando_recusa_set_sensivel_e_referencia_em_claro(monkeypatch: pytest.MonkeyPatch) -> None:
    for extra in (("--set", "REMOBS_X_TOKEN=abc"), ("--secret-from", "REMOBS_X=valor-em-claro")):
        aws = _AwsFalso()
        monkeypatch.setattr(reg, "run_aws", aws)
        monkeypatch.setattr("sys.argv", ["x.py", "--profile", "p", "--image", IMAGEM, *extra])
        with pytest.raises((SystemExit, ValueError)):
            reg.main()
        assert aws.registrado is None


# --- 6: campos de topo -------------------------------------------------------------------------------------

def test_campos_de_topo_chegam_ao_payload_e_os_somente_leitura_nao() -> None:
    origem = _origem()
    topo = origem["taskDefinition"]
    topo["volumes"] = [{"name": "dados"}]
    topo["runtimePlatform"] = {"cpuArchitecture": "ARM64", "operatingSystemFamily": "LINUX"}
    topo["ephemeralStorage"] = {"sizeInGiB": 30}
    for campo in SOMENTE_LEITURA:
        topo[campo] = "x"
    payload = _montar(origem)
    for campo in ("volumes", "runtimePlatform", "ephemeralStorage"):
        assert payload[campo] == topo[campo]
    assert not set(SOMENTE_LEITURA) & set(payload)
    assert payload["family"] == "remobs-inventario-backend"


# --- 7: papel da tarefa ------------------------------------------------------------------------------------------

def test_sem_argumento_o_papel_da_origem_permanece(monkeypatch: pytest.MonkeyPatch) -> None:
    aws = _rodar(monkeypatch, "--profile", "p", "--image", IMAGEM)
    assert aws.registrado["taskRoleArn"] == _origem()["taskDefinition"]["taskRoleArn"]


def test_com_argumento_o_papel_e_trocado(monkeypatch: pytest.MonkeyPatch) -> None:
    novo = "arn:aws:iam::000000000000:role/outro"
    aws = _rodar(monkeypatch, "--profile", "p", "--image", IMAGEM, "--task-role-arn", novo)
    assert aws.registrado["taskRoleArn"] == novo


# --- 8: nomes sensíveis ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nome", ["DB_PASS", "PGPWD", "AWS_CREDENTIALS", "REMOBS_DATABASE_URL", "SENTRY_DSN"])
def test_recusa_outros_nomes_sensiveis_novos(nome: str) -> None:
    with pytest.raises(ValueError) as erro:
        _montar(extra_environment={nome: "valor-qualquer-0123456789"})
    assert nome in str(erro.value)
    assert "valor-qualquer-0123456789" not in str(erro.value)


# --- 9: etiqueta da imagem ---------------------------------------------------------------------------------------------

def test_aceita_imagem_por_resumo() -> None:
    imagem = "registry.invalid/repo@sha256:" + "a" * 64
    assert _montar(image=imagem)["containerDefinitions"][0]["image"] == imagem


@pytest.mark.parametrize(
    "imagem",
    ["repo: ", "r:1 2", "repo@sha256:abc", "repo@sha256:" + "g" * 64, "repo@", "registry.invalid/repo:1 "],
)
def test_recusa_imagem_com_espaco_etiqueta_vazia_ou_resumo_invalido(imagem: str) -> None:
    with pytest.raises(ValueError):
        _montar(image=imagem)


# --- 10: varredura de literais ------------------------------------------------------------------------------------------

def test_varredura_falha_quando_uma_raiz_esperada_nao_existe(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    ausente = tmp_path / "nao-existe"
    monkeypatch.setattr(varredura, "RAIZES", [*varredura.RAIZES, ausente])
    with pytest.raises(AssertionError) as erro:
        varredura.test_nenhum_literal_com_cara_de_segredo()
    assert "nao-existe" in str(erro.value)
