"""Contrato da configuração da API externa de plataformas.

- Token e endereço vêm de `REMOBS_PNBOIA_TOKEN` e `REMOBS_PNBOIA_BASE_URL` (campos `pnboia_token` e
  `pnboia_base_url` de `Settings`), sem valor padrão no código.
- Sem a variável, a rota de prévia responde 503 com código `pnboia_not_configured`, sem chamada de saída.
- Com a variável, a prévia consulta o endereço configurado enviando o token configurado.
- A gravação não depende da variável nem chama a API externa.
- O script de importação exige o argumento ou a variável.
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import sys
import types
import urllib.parse
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Importado primeiro: define o ambiente de teste antes de `app.core.config` carregar.
from test_auth_inventory_contract import auth_headers, client, database_schema  # noqa: F401,I001

from app.core.config import Settings, settings  # noqa: E402
from app.services import pnboia_platforms as servico  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]
ADMIN = auth_headers(["*"], user_id=1, username="admin")
TOKEN = "token-so-do-teste"
BASE = "http://api-externa-falsa.invalid"
VARIAVEIS = ("REMOBS_PNBOIA_TOKEN", "REMOBS_PNBOIA_BASE_URL")


class _Resposta:
    def __init__(self, dados) -> None:
        self._corpo = json.dumps(dados).encode()

    def read(self) -> bytes:
        return self._corpo

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _api_externa_falsa(monkeypatch: pytest.MonkeyPatch, *, permitida: bool = True) -> list[str]:
    chamadas: list[str] = []

    def urlopen(request, timeout=None):
        chamadas.append(request.full_url)
        if not permitida:
            raise AssertionError("chamada de saída não esperada")
        return _Resposta([{"buoy_id": 99, "name": "Boia Falsa 99", "type": "BOIA", "mode": "OPERACAO"}])

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    return chamadas


def _configurar(monkeypatch: pytest.MonkeyPatch, token: str, base_url: str) -> None:
    # Vale para quem lê de `settings` e para quem lê o ambiente na hora da chamada.
    for nome, valor in zip(VARIAVEIS, (token, base_url)):
        monkeypatch.setenv(nome, valor)
    monkeypatch.setitem(settings.__dict__, "pnboia_token", token)
    monkeypatch.setitem(settings.__dict__, "pnboia_base_url", base_url)


# --- configuração sem padrão -------------------------------------------------------------

def test_configuracao_sem_variavel_nao_tem_token_nem_endereco(monkeypatch: pytest.MonkeyPatch) -> None:
    for nome in VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)
    carregada = Settings(_env_file=None)
    assert not carregada.pnboia_token
    assert not carregada.pnboia_base_url


def test_configuracao_le_as_duas_variaveis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REMOBS_PNBOIA_TOKEN", TOKEN)
    monkeypatch.setenv("REMOBS_PNBOIA_BASE_URL", BASE)
    carregada = Settings(_env_file=None)
    assert carregada.pnboia_token == TOKEN
    assert carregada.pnboia_base_url == BASE


def test_servico_nao_tem_token_nem_endereco_padrao() -> None:
    assert not hasattr(servico, "DEFAULT_PNBOIA_TOKEN")
    assert not hasattr(servico, "DEFAULT_PNBOIA_BASE_URL")
    for funcao in (servico.fetch_available_buoys, servico.fetch_buoy_metadata, servico.fetch_platform_payloads):
        parametros = inspect.signature(funcao).parameters
        for nome in ("token", "base_url"):
            vazio = parametros[nome].default in (inspect.Parameter.empty, None, "")  # valor nunca é impresso
            assert vazio, f"{funcao.__name__}.{nome} tem valor padrão"


# --- rotas ---------------------------------------------------------------------------------

@pytest.mark.parametrize("token,base_url", [("", ""), ("", BASE), (TOKEN, "")])
def test_previa_sem_variavel_responde_503_sem_chamada_de_saida(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, token: str, base_url: str
) -> None:
    chamadas = _api_externa_falsa(monkeypatch, permitida=False)
    _configurar(monkeypatch, token, base_url)
    resposta = client.get("/platforms/pnboia/preview", headers=ADMIN)
    assert resposta.status_code == 503, resposta.text
    assert resposta.json()["error"]["code"] == "pnboia_not_configured"
    assert chamadas == []


def test_previa_com_variavel_consulta_o_endereco_e_envia_o_token_configurados(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas = _api_externa_falsa(monkeypatch)
    _configurar(monkeypatch, TOKEN, BASE)
    resposta = client.get("/platforms/pnboia/preview", headers=ADMIN)
    assert resposta.status_code == 200, resposta.text
    corpo = resposta.json()
    assert [item["name"] for item in corpo["items"]] == ["Boia Falsa 99"]
    assert corpo["errors"] == []
    assert chamadas, "a API externa falsa deveria ter sido consultada"
    for url in chamadas:
        endereco_certo = url.startswith(BASE + "/")
        token_certo = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("token") == [TOKEN]
        assert endereco_certo, "endereço consultado difere do configurado"
        assert token_certo, "token enviado difere do configurado"


def test_gravacao_nao_depende_da_variavel_nem_chama_a_api_externa(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas = _api_externa_falsa(monkeypatch, permitida=False)
    _configurar(monkeypatch, "", "")
    nome = f"Boia gravada sem variavel {uuid.uuid4()}"
    plataforma = {
        "name": nome,
        "platform_type": "boia",
        "manufacturer": "Axys",
        "model": "3M",
        "operational_status": "em_operacao",
        "description": "Boia de teste da API.",
    }
    resposta = client.post("/platforms/pnboia/sync", headers=ADMIN, json={"platforms": [plataforma]})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json() == {"created": 1, "updated": 0}
    assert chamadas == []
    listadas = client.get("/platforms", headers=ADMIN, params={"active_only": True}).json()["items"]
    assert any(item["name"] == nome for item in listadas)


# --- script de importação -------------------------------------------------------------------

def _script(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    monkeypatch.setitem(sys.modules, "psycopg2", types.ModuleType("psycopg2"))
    caminho = BACKEND_DIR / "scripts" / "import_pnboia_platforms.py"
    spec = importlib.util.spec_from_file_location("import_pnboia_platforms_sob_teste", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _argumentos(monkeypatch: pytest.MonkeyPatch, *argv: str, **ambiente: str):
    modulo = _script(monkeypatch)
    for nome in VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in ambiente.items():
        monkeypatch.setenv(nome, valor)
    monkeypatch.setattr(sys, "argv", ["import_pnboia_platforms.py", "--dry-run", *argv])
    return modulo.parse_args()


@pytest.mark.parametrize(
    "argv,ambiente",
    [
        ((), {}),
        (("--pnboia-base-url", BASE), {}),
        ((), {"REMOBS_PNBOIA_BASE_URL": BASE}),
        (("--pnboia-token", TOKEN), {}),
        ((), {"REMOBS_PNBOIA_TOKEN": TOKEN}),
    ],
    ids=["nada", "so_endereco_arg", "so_endereco_var", "so_token_arg", "so_token_var"],
)
def test_script_sem_token_ou_sem_endereco_recusa(monkeypatch: pytest.MonkeyPatch, argv: tuple, ambiente: dict) -> None:
    with pytest.raises(SystemExit) as erro:
        _argumentos(monkeypatch, *argv, **ambiente)
    assert erro.value.code not in (0, None)


def test_script_aceita_argumentos(monkeypatch: pytest.MonkeyPatch) -> None:
    args = _argumentos(monkeypatch, "--pnboia-token", TOKEN, "--pnboia-base-url", BASE)
    token_certo, base_certa = args.pnboia_token == TOKEN, args.pnboia_base_url == BASE
    assert token_certo and base_certa


def test_script_aceita_variaveis(monkeypatch: pytest.MonkeyPatch) -> None:
    args = _argumentos(monkeypatch, REMOBS_PNBOIA_TOKEN=TOKEN, REMOBS_PNBOIA_BASE_URL=BASE)
    token_certo, base_certa = args.pnboia_token == TOKEN, args.pnboia_base_url == BASE
    assert token_certo and base_certa
