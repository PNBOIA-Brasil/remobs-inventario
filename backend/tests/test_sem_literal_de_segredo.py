"""Código de aplicação, scripts e front não carregam valor fixo com cara de credencial.

Padrões recusados (por linha, sem diferenciar maiúsculas):
- atribuição, argumento nomeado, chave de objeto ou padrão de parâmetro, com nome contendo
  token / secret / password / passwd / api_key, e valor texto de 16+ caracteres sem espaço;
- `getenv` / `environ.get` com nome desse tipo e valor padrão de 16+ caracteres sem espaço;
- cabeçalho Authorization com valor fixo (Bearer/Basic/Token + 16+ caracteres).
A falha lista só `arquivo:linha (tipo)`; o valor nunca é impresso.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
RAIZES = [BACKEND_DIR / "app", BACKEND_DIR / "scripts", BACKEND_DIR / "alembic", REPO_DIR / "frontend" / "src"]
IGNORAR = {"tests", ".venv", "node_modules", "__pycache__", "dist", "build"}
EXTENSOES = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

_NOME = r"[A-Za-z0-9_.\-]*(?:token|secret|password|passwd|api[_-]?key)[A-Za-z0-9_\-]*"
_PADROES = {
    "valor fixo em nome sensivel": re.compile(
        rf"{_NOME}[\"']?\s*(?::\s*[A-Za-z_][\w\[\], |.]*)?\s*[=:]\s*[\"'`][^\s\"'`${{}}]{{16,}}[\"'`]", re.I
    ),
    "padrao de getenv sensivel": re.compile(
        r"(?:getenv|environ\.get)\(\s*[\"'][^\"']*(?:token|secret|password|passwd|api[_-]?key)[^\"']*[\"']\s*,\s*[\"'][^\s\"']{16,}[\"']",
        re.I,
    ),
    "cabecalho Authorization fixo": re.compile(
        r"(?:authorization[\"']?\s*[:=]\s*[\"'`]|[\"'`])(?:bearer|basic|token)\s+[A-Za-z0-9._~+/=\-]{16,}[\"'`]", re.I
    ),
}


def varrer_linhas(linhas: list[str]) -> list[tuple[int, str]]:
    return [(n, tipo) for n, linha in enumerate(linhas, 1) for tipo, padrao in _PADROES.items() if padrao.search(linha)]


def _arquivos():
    for raiz in RAIZES:
        for caminho in raiz.rglob("*") if raiz.exists() else []:
            if caminho.is_file() and caminho.suffix in EXTENSOES and not IGNORAR & set(caminho.relative_to(raiz).parts):
                yield caminho


def test_nenhum_literal_com_cara_de_segredo() -> None:
    ausentes = [raiz.relative_to(REPO_DIR).as_posix() if raiz.is_relative_to(REPO_DIR) else str(raiz) for raiz in RAIZES if not raiz.exists()]
    assert ausentes == [], "raízes esperadas não existem: " + "; ".join(ausentes)
    achados = []
    for caminho in _arquivos():
        linhas = caminho.read_text(encoding="utf-8", errors="replace").splitlines()
        for numero, tipo in varrer_linhas(linhas):
            achados.append(f"{caminho.relative_to(REPO_DIR).as_posix()}:{numero} ({tipo})")
    assert achados == [], "literais encontrados (valor omitido): " + "; ".join(achados)


def test_varredura_acha_os_formatos_recusados_e_ignora_os_aceitos() -> None:
    recusados = [
        'TOKEN_PADRAO = "abcdefghijklmnop1234"',
        'jwt_secret: str = "abcdefghijklmnop1234"',
        "parser.add_argument('--x', default=os.getenv('REMOBS_X_TOKEN', 'abcdefghijklmnop1234'))",
        'headers = {"Authorization": "Bearer abcdefghijklmnop1234"}',
        'const apiKey = "abcdefghijklmnop1234";',
        '  "password": "abcdefghijklmnop1234",',
    ]
    aceitos = [
        'jwt_secret: str = ""',
        'token = os.getenv("REMOBS_X_TOKEN")',
        'headers = {"Authorization": f"Bearer {token}"}',
        "headers: { Authorization: `Bearer ${token}` }",
        'type="password"',
        'placeholder="Digite a senha de acesso do usuario"',
        'password_hint = "uma frase com espacos longa o bastante"',
        'if password == "abcdefghijklmnop1234": pass',
    ]
    for linha in recusados:
        assert varrer_linhas([linha]), linha[:20]
    for linha in aceitos:
        assert not varrer_linhas([linha]), linha[:20]
