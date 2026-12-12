from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Ignora cópias de conflito do Syncthing (ex.: test_x.sync-conflict-....py) na coleta.
collect_ignore_glob = ["*sync-conflict*"]


# Ambiente de teste definido antes de qualquer import de `app`.


def _configure_test_environment() -> None:
    db_path = Path(__file__).parent / f"test-{uuid.uuid4().hex}.sqlite"
    # Remove leftovers from runs anteriores (Windows pode manter lock no arquivo fixo).
    for stale in Path(__file__).parent.glob("test*.sqlite"):
        try:
            stale.unlink()
        except OSError:
            pass

    storage_path = Path(__file__).parent / "test_storage"
    if storage_path.exists():
        for child in storage_path.rglob("*"):
            if child.is_file():
                try:
                    child.unlink()
                except OSError:
                    pass
        for child in sorted(storage_path.rglob("*"), reverse=True):
            if child.is_dir():
                try:
                    child.rmdir()
                except OSError:
                    pass
        try:
            storage_path.rmdir()
        except OSError:
            pass

    os.environ.setdefault("REMOBS_DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    os.environ.setdefault("REMOBS_DATABASE_SCHEMA", "")
    os.environ.setdefault("REMOBS_JWT_SECRET", "segredo-de-teste-remobs-com-tamanho-seguro")
    os.environ.setdefault("REMOBS_JWT_ISSUER", "remobs-users")
    os.environ.setdefault("REMOBS_JWT_AUDIENCE", "remobs-api")
    os.environ.setdefault("REMOBS_ENVIRONMENT", "test")
    os.environ.setdefault("REMOBS_STORAGE_LOCAL_PATH", str(storage_path))


_configure_test_environment()
