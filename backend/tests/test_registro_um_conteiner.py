"""Revisão de origem com mais de um contêiner é recusada (o script copia só um)."""

import copy

import pytest

from scripts import register_inventory_task_definition as reg


def test_recusa_origem_com_mais_de_um_conteiner() -> None:
    origem = {"taskDefinition": {"containerDefinitions": [{"name": "a"}, {"name": "b"}]}}
    with pytest.raises(ValueError):
        reg.build_payload(
            copy.deepcopy(origem),
            "registry.invalid/x:1",
            task_role_arn=None,
            s3_bucket="b",
            s3_region="r",
            s3_prefix="p",
            enable_s3=False,
        )
