from __future__ import annotations

import argparse
import json
import os
import re
import sys
import subprocess
import tempfile
from pathlib import Path
from typing import Any


DEFAULT_REGION = "sa-east-1"
DEFAULT_SOURCE_TASK_DEFINITION = "remobs-inventario-backend"
DEFAULT_S3_BUCKET = "inventario-remobs"
DEFAULT_S3_PREFIX = "remobs-inventario"


def run_aws(args: list[str], *, profile: str, region: str) -> Any:
    command = ["aws", *args, "--profile", profile, "--region", region, "--output", "json"]
    completed = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(completed.stdout)


def environment_with_storage(
    environment: list[dict[str, str]],
    *,
    s3_bucket: str,
    s3_region: str,
    s3_prefix: str,
    enable_s3: bool,
) -> list[dict[str, str]]:
    values = {item["name"]: item.get("value", "") for item in environment}
    values["REMOBS_DATABASE_SSL"] = "require"
    if enable_s3:
        values["REMOBS_STORAGE_BACKEND"] = "s3"
        values["REMOBS_STORAGE_S3_BUCKET"] = s3_bucket
        values["REMOBS_STORAGE_S3_REGION"] = s3_region
        values["REMOBS_STORAGE_S3_PREFIX"] = s3_prefix
    return [{"name": key, "value": value} for key, value in values.items()]


SENSITIVE_MARKERS = ("SECRET", "TOKEN", "PASSWORD", "KEY", "PASS", "PWD", "CRED", "DATABASE_URL", "DSN")


def is_sensitive_name(name: str) -> bool:
    return any(marker in name.upper() for marker in SENSITIVE_MARKERS)


def require_pinned_image(image: str) -> None:
    # A etiqueta é o que vem depois de ":" no último trecho; "host:5000/repo" não tem etiqueta.
    # Resumo (`@sha256:<64 hex>`) é imutável e dispensa etiqueta.
    name, _, digest = image.partition("@")
    tag = name.rsplit("/", 1)[-1].partition(":")[2]
    pinned = bool(re.fullmatch(r"sha256:[0-9a-f]{64}", digest)) if digest else bool(tag) and tag.lower() != "latest"
    if re.search(r"\s", image) or not pinned:
        raise ValueError("A imagem precisa ter etiqueta fixa (não vazia e diferente de latest) ou resumo sha256.")


SECRET_REF_PREFIXES = ("arn:aws:secretsmanager:", "arn:aws:ssm:", "/")
READ_ONLY_FIELDS = (
    "taskDefinitionArn", "revision", "status", "requiresAttributes", "compatibilities",
    "registeredAt", "registeredBy", "deregisteredAt",
)


def build_payload(
    task_definition: dict[str, Any],
    image: str,
    *,
    task_role_arn: str | None,
    s3_bucket: str,
    s3_region: str,
    s3_prefix: str,
    enable_s3: bool,
    extra_environment: dict[str, str] | None = None,
    secret_refs: dict[str, str] | None = None,
) -> dict[str, Any]:
    source = task_definition["taskDefinition"]
    if len(source["containerDefinitions"]) != 1:
        raise ValueError("A revisão de origem precisa ter exatamente um contêiner.")
    container = source["containerDefinitions"][0]
    require_pinned_image(image)
    original = {item["name"]: item.get("value", "") for item in container.get("environment", [])}
    for name in sorted(original):
        if is_sensitive_name(name):
            print(f"AVISO: variável sensível {name} mantida como na origem.", file=sys.stderr)
    environment = environment_with_storage(
        container.get("environment", []),
        s3_bucket=s3_bucket,
        s3_region=s3_region,
        s3_prefix=s3_prefix,
        enable_s3=enable_s3,
    )
    for name, value in (extra_environment or {}).items():
        if is_sensitive_name(name):
            raise ValueError(f"Variável sensível não pode ser acrescentada ou alterada por aqui: {name}")
        environment = [item for item in environment if item["name"] != name] + [{"name": name, "value": value}]
    secrets = list(container.get("secrets", []))
    for name, reference in (secret_refs or {}).items():
        if not reference.startswith(SECRET_REF_PREFIXES):
            raise ValueError(f"A referência de {name} precisa ser um ARN do Secrets Manager/SSM ou um caminho de parâmetro.")
        secrets = [item for item in secrets if item["name"] != name] + [{"name": name, "valueFrom": reference}]
        environment = [item for item in environment if item["name"] != name]
    container_payload = {**container, "image": image, "environment": environment}
    if secrets:
        container_payload["secrets"] = secrets

    payload: dict[str, Any] = {k: v for k, v in source.items() if k not in READ_ONLY_FIELDS}
    payload["containerDefinitions"] = [container_payload]
    resolved_task_role = task_role_arn or source.get("taskRoleArn")
    if resolved_task_role:
        payload["taskRoleArn"] = resolved_task_role
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Registra nova revisão do task definition do REMOBS Inventário.")
    parser.add_argument("--source-task-definition", default=DEFAULT_SOURCE_TASK_DEFINITION)
    parser.add_argument("--image")
    parser.add_argument("--profile")
    parser.add_argument("--region", default=DEFAULT_REGION)
    parser.add_argument("--task-role-arn")
    parser.add_argument("--s3-bucket", default=DEFAULT_S3_BUCKET)
    parser.add_argument("--s3-prefix", default=DEFAULT_S3_PREFIX)
    parser.add_argument("--enable-s3", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--set", action="append", default=[], metavar="NOME=VALOR", help="variável de ambiente (repetível)")
    parser.add_argument("--secret-from", action="append", default=[], metavar="NOME=REFERENCIA", help="segredo por referência (repetível)")
    args = parser.parse_args()
    if not args.profile or not args.image:
        parser.error("--profile e --image são obrigatórios")
    try:
        require_pinned_image(args.image)
    except ValueError as exc:
        parser.error(str(exc))

    source = run_aws(
        ["ecs", "describe-task-definition", "--task-definition", args.source_task_definition],
        profile=args.profile,
        region=args.region,
    )
    payload = build_payload(
        source,
        args.image,
        task_role_arn=args.task_role_arn or None,
        s3_bucket=args.s3_bucket,
        s3_region=args.region,
        s3_prefix=args.s3_prefix,
        enable_s3=args.enable_s3,
        extra_environment=dict(item.split("=", 1) for item in args.set),
        secret_refs=dict(item.split("=", 1) for item in args.secret_from),
    )

    fd, path = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    temp_path = Path(path)
    try:
        temp_path.write_text(json.dumps(payload), encoding="utf-8")
        response = run_aws(
            ["ecs", "register-task-definition", "--cli-input-json", f"file://{temp_path}"],
            profile=args.profile,
            region=args.region,
        )
    finally:
        temp_path.unlink(missing_ok=True)

    print(json.dumps({"task_definition_arn": response["taskDefinition"]["taskDefinitionArn"]}, sort_keys=True))


if __name__ == "__main__":
    main()
