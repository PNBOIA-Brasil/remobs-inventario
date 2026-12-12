"""Fluxos do redesenho: aprovação por linha, finalidade, entrada, aquisição e leitura de etiqueta."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from test_auth_inventory_contract import _bearer, _stock_at, auth_headers, client, database_schema  # noqa: F401

ADMIN = auth_headers(["*"], user_id=1, username="admin")
REQUESTER = _bearer(["inventory:withdrawal:request", "inventory:item:read"], user_id=8, username="campo", roles=["operacao"])
PAIOL = _bearer(
    [
        "inventory:item:read",
        "inventory:custody:read",
        "inventory:withdrawal:approve",
        "inventory:withdrawal:deliver",
        "inventory:return:decide",
        "inventory:writeoff:decide",
    ],
    user_id=3,
    username="paiol",
    roles=["paiol"],
)


def _item(client: TestClient, *, quantity: int, item_type: str = "consumable", **extra) -> tuple[str, str]:
    response = client.post(
        "/inventory/items",
        headers=ADMIN,
        json={
            "item_type": item_type,
            "name": f"Item fluxo {uuid.uuid4()}",
            "category_name": "Fluxo",
            "location_name": "Paiol fluxo",
            "unit": "un",
            "initial_quantity": quantity,
            "reason": "Carga inicial.",
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["id"], body["balances"][0]["location_id"]


def _order(client: TestClient, lines: list[tuple[str, str, int]], **extra) -> dict:
    response = client.post(
        "/inventory/withdrawals",
        headers=REQUESTER,
        json={
            "reason": "Manutenção de campo.",
            "lines": [{"item_id": i, "from_location_id": loc, "quantity": q} for i, loc, q in lines],
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_aprova_por_linha_parcial_e_recusa(client: TestClient) -> None:
    a_id, a_loc = _item(client, quantity=5)
    b_id, b_loc = _item(client, quantity=4)
    order = _order(client, [(a_id, a_loc, 3), (b_id, b_loc, 2)])
    line_a = next(line for line in order["lines"] if line["item_id"] == a_id)
    line_b = next(line for line in order["lines"] if line["item_id"] == b_id)

    too_much = client.post(
        f"/inventory/withdrawals/{order['id']}/approve",
        headers=PAIOL,
        json={"reason": "Excesso.", "lines": [{"line_id": line_a["id"], "quantity": 4}]},
    )
    assert too_much.status_code == 422

    approved = client.post(
        f"/inventory/withdrawals/{order['id']}/approve",
        headers=PAIOL,
        json={
            "reason": "Parcial por saldo.",
            "lines": [{"line_id": line_a["id"], "quantity": 1}, {"line_id": line_b["id"], "quantity": 0}],
        },
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["status"] == "approved"
    statuses = {line["item_id"]: (line["status"], line["quantity"]) for line in body["lines"]}
    assert statuses == {a_id: ("reserved", 1), b_id: ("rejected", 2)}
    assert _stock_at(client, ADMIN, a_id, "Paiol fluxo")["reserved_quantity"] == 1
    assert _stock_at(client, ADMIN, b_id, "Paiol fluxo")["reserved_quantity"] == 0

    delivered = client.post(f"/inventory/withdrawals/{order['id']}/deliver", headers=PAIOL, json={"reason": "Entregue."})
    assert delivered.status_code == 200, delivered.text
    assert _stock_at(client, ADMIN, a_id, "Paiol fluxo")["quantity"] == 4
    assert _stock_at(client, ADMIN, b_id, "Paiol fluxo")["quantity"] == 4

    writeoff = client.post(
        f"/inventory/withdrawals/{order['id']}/lines/{line_a['id']}/writeoff",
        headers=REQUESTER,
        json={"quantity": 1, "reason": "Consumido."},
    )
    event_id = writeoff.json()["events"][0]["id"]
    listed = client.get("/inventory/withdrawals", headers=PAIOL).json()["items"]
    assert any(event["id"] == event_id for item in listed for event in item["events"])
    closed = client.post(f"/inventory/custody-events/{event_id}/accept", headers=PAIOL, json={"reason": "Conferido."})
    assert closed.json()["status"] == "closed"


def test_aprovacao_com_todas_as_linhas_zeradas_recusa_o_pedido(client: TestClient) -> None:
    a_id, a_loc = _item(client, quantity=2)
    order = _order(client, [(a_id, a_loc, 2)])
    response = client.post(
        f"/inventory/withdrawals/{order['id']}/approve",
        headers=PAIOL,
        json={"reason": "Sem necessidade.", "lines": [{"line_id": order["lines"][0]["id"], "quantity": 0}]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"
    assert _stock_at(client, ADMIN, a_id, "Paiol fluxo")["reserved_quantity"] == 0


def test_finalidade_emprestimo_exige_prazo_e_plataforma_exige_destino(client: TestClient) -> None:
    from datetime import date, timedelta

    a_id, a_loc = _item(client, quantity=3)
    line = [{"item_id": a_id, "from_location_id": a_loc, "quantity": 1}]

    sem_prazo = client.post("/inventory/withdrawals", headers=REQUESTER, json={"reason": "Empréstimo.", "lines": line, "purpose": "emprestimo"})
    assert sem_prazo.status_code == 422
    assert sem_prazo.json()["error"]["code"] == "due_date_required"

    passado = (date.today() - timedelta(days=1)).isoformat()
    vencido = client.post(
        "/inventory/withdrawals",
        headers=REQUESTER,
        json={"reason": "Empréstimo.", "lines": line, "purpose": "emprestimo", "due_date": passado},
    )
    assert vencido.status_code == 422

    prazo = (date.today() + timedelta(days=3)).isoformat()
    ok = client.post(
        "/inventory/withdrawals",
        headers=REQUESTER,
        json={"reason": "Empréstimo.", "lines": line, "purpose": "emprestimo", "due_date": prazo},
    )
    assert ok.status_code == 201, ok.text
    assert (ok.json()["purpose"], ok.json()["due_date"]) == ("emprestimo", prazo)

    sem_destino = client.post("/inventory/withdrawals", headers=REQUESTER, json={"reason": "Instalação.", "lines": line, "purpose": "plataforma"})
    assert sem_destino.status_code == 422

    platform = client.post("/platforms", headers=ADMIN, json={"name": f"Boia fluxo {uuid.uuid4()}", "platform_type": "boia"})
    assert platform.status_code == 201, platform.text
    destino = client.post(
        "/inventory/withdrawals",
        headers=REQUESTER,
        json={"reason": "Instalação.", "lines": line, "purpose": "plataforma", "platform_id": platform.json()["id"]},
    )
    assert destino.status_code == 201, destino.text
    assert destino.json()["platform_name"] == platform.json()["name"]
    assert destino.json()["due_date"] is None

    padrao = _order(client, [(a_id, a_loc, 1)])
    assert padrao["purpose"] == "consumo"


def test_entrada_soma_saldo_grava_movimento_e_historico(client: TestClient) -> None:
    item_id, loc = _item(client, quantity=1, minimum_stock_national=5)

    campo = client.post(
        "/inventory/receipts",
        headers=REQUESTER,
        json={"origin": "compra", "location_id": loc, "lines": [{"item_id": item_id, "quantity": 1}]},
    )
    assert campo.status_code == 403

    duplicada = client.post(
        "/inventory/receipts",
        headers=PAIOL,
        json={"origin": "compra", "location_id": loc, "lines": [{"item_id": item_id, "quantity": 1}] * 2},
    )
    assert duplicada.status_code == 422

    response = client.post(
        "/inventory/receipts",
        headers=PAIOL,
        json={
            "origin": "compra",
            "document": "NF 004.221",
            "location_id": loc,
            "notes": "Conferido com a nota.",
            "lines": [{"item_id": item_id, "quantity": 6}],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["total_quantity"] == 6
    movement = body["movements"][0]
    assert (movement["movement_type"], movement["status"], movement["to_location_id"]) == ("entrada", "completed", loc)
    assert movement["reason"] == "Compra · documento NF 004.221. Conferido com a nota."
    assert _stock_at(client, ADMIN, item_id, "Paiol fluxo")["quantity"] == 7

    history = client.get(f"/inventory/items/{item_id}/history", headers=ADMIN).json()
    assert any(entry["action"] == "receipt_registered" for entry in history["audit_logs"])


def _needs_for(client: TestClient, item_id: str) -> list[dict]:
    response = client.get("/inventory/acquisitions", headers=REQUESTER)
    assert response.status_code == 200, response.text
    return [need for need in response.json()["items"] if need["item_id"] == item_id]


def test_aquisicao_sugerida_pelo_minimo_segue_etapas_e_fecha_na_entrada(client: TestClient) -> None:
    item_id, loc = _item(client, quantity=2, minimum_stock_national=5, ideal_stock=10)
    [need] = _needs_for(client, item_id)
    assert (need["status"], need["quantity"], need["origin"], need["priority"]) == ("sugerida", 8, "automatica", "media")

    # Nova queda de saldo não duplica a sugestão aberta.
    order = _order(client, [(item_id, loc, 1)])
    client.post(f"/inventory/withdrawals/{order['id']}/approve", headers=PAIOL, json={"reason": "Ok."})
    client.post(f"/inventory/withdrawals/{order['id']}/deliver", headers=PAIOL, json={"reason": "Ok."})
    assert len(_needs_for(client, item_id)) == 1

    forbidden = client.patch(f"/inventory/acquisitions/{need['id']}", headers=PAIOL, json={"status": "aprovada", "reason": "Ok."})
    assert forbidden.status_code == 403
    skip = client.patch(f"/inventory/acquisitions/{need['id']}", headers=ADMIN, json={"status": "atendida", "reason": "Pular."})
    assert skip.status_code == 409

    for step in ("aprovada", "em_compra"):
        moved = client.patch(
            f"/inventory/acquisitions/{need['id']}",
            headers=ADMIN,
            json={"status": step, "process_number": "PROC-7", "reason": f"Etapa {step}."},
        )
        assert moved.status_code == 200, moved.text
    assert moved.json()["process_number"] == "PROC-7"

    partial = client.post(
        "/inventory/receipts",
        headers=PAIOL,
        json={"origin": "compra", "location_id": loc, "lines": [{"item_id": item_id, "quantity": 3}]},
    )
    assert partial.status_code == 201, partial.text
    [need] = _needs_for(client, item_id)
    assert (need["status"], need["received_quantity"]) == ("em_compra", 3)

    client.post(
        "/inventory/receipts",
        headers=PAIOL,
        json={"origin": "compra", "location_id": loc, "lines": [{"item_id": item_id, "quantity": 5}]},
    )
    needs = _needs_for(client, item_id)
    assert [(n["status"], n["received_quantity"]) for n in needs] == [("atendida", 8)]


def test_aquisicao_manual_e_varredura(client: TestClient) -> None:
    item_id, _ = _item(client, quantity=0)
    created = client.post(
        "/inventory/acquisitions",
        headers=ADMIN,
        json={"item_id": item_id, "quantity": 4, "priority": "alta", "reason": "Reposição planejada."},
    )
    assert created.status_code == 201, created.text
    assert (created.json()["status"], created.json()["origin"]) == ("aprovada", "manual")
    assert client.post("/inventory/acquisitions/suggest", headers=ADMIN).status_code == 200
    assert len(_needs_for(client, item_id)) == 1


def test_busca_de_itens_acha_por_patrimonio_e_serie(client: TestClient) -> None:
    patrimonio = f"PAT-{uuid.uuid4().hex[:8]}"
    serie = f"SN-{uuid.uuid4().hex[:8]}"
    item_id, _ = _item(client, quantity=1, item_type="permanent_component", patrimony_number=patrimonio, serial_number=serie)

    for code in (patrimonio, serie.lower()):
        found = client.get("/inventory/items", headers=REQUESTER, params={"q": code}).json()["items"]
        assert [item["id"] for item in found] == [item_id]


def test_admin_do_inventario_executa_todo_o_fluxo_inclusive_no_proprio_pedido(client: TestClient) -> None:
    gestor = _bearer(
        ["inventory:item:read", "inventory:movement:approve", "inventory:withdrawal:request"],
        user_id=24,
        username="gestor",
        roles=["inventario-admin"],
    )
    a_id, a_loc = _item(client, quantity=5)

    # Pedido de outra pessoa: admin vê, aprova, entrega, registra devolução por ela e aceita.
    order = _order(client, [(a_id, a_loc, 2)])
    assert any(item["id"] == order["id"] for item in client.get("/inventory/withdrawals", headers=gestor).json()["items"])
    line_id = order["lines"][0]["id"]
    for step in ("approve", "deliver"):
        response = client.post(f"/inventory/withdrawals/{order['id']}/{step}", headers=gestor, json={"reason": f"Gestão: {step}."})
        assert response.status_code == 200, response.text
    returned = client.post(
        f"/inventory/withdrawals/{order['id']}/lines/{line_id}/return",
        headers=gestor,
        json={"quantity": 1, "reason": "Devolução registrada no balcão pelo admin."},
    )
    assert returned.status_code == 200, returned.text
    event_id = returned.json()["events"][0]["id"]
    accepted = client.post(f"/inventory/custody-events/{event_id}/accept", headers=gestor, json={"reason": "Conferido."})
    assert accepted.status_code == 200, accepted.text

    # Próprio pedido: pede, aprova, entrega, baixa e aceita a baixa.
    own = client.post(
        "/inventory/withdrawals",
        headers=gestor,
        json={"reason": "Pedido do gestor.", "lines": [{"item_id": a_id, "from_location_id": a_loc, "quantity": 1}]},
    ).json()
    own_line = own["lines"][0]["id"]
    assert client.post(f"/inventory/withdrawals/{own['id']}/approve", headers=gestor, json={"reason": "Autoaprovação do gestor."}).status_code == 200
    assert client.post(f"/inventory/withdrawals/{own['id']}/deliver", headers=gestor, json={"reason": "Retirei."}).status_code == 200
    writeoff = client.post(
        f"/inventory/withdrawals/{own['id']}/lines/{own_line}/writeoff", headers=gestor, json={"quantity": 1, "reason": "Consumido."}
    )
    assert writeoff.status_code == 200, writeoff.text
    closed = client.post(f"/inventory/custody-events/{writeoff.json()['events'][0]['id']}/accept", headers=gestor, json={"reason": "Ok."})
    assert closed.json()["status"] == "closed"

    trail = client.get(f"/inventory/withdrawals/{own['id']}", headers=gestor).json()["audit_trail"]
    assert [entry["action"] for entry in trail] == [
        "withdrawal_requested",
        "withdrawal_self_approved",
        "withdrawal_delivered",
        "writeoff_requested",
        "writeoff_accepted",
    ]
    assert all(entry["actor_username"] == "gestor" for entry in trail)


def test_paiol_comum_continua_sem_decidir_o_proprio_pedido(client: TestClient) -> None:
    a_id, a_loc = _item(client, quantity=2)
    own = client.post(
        "/inventory/withdrawals",
        headers=_bearer(["inventory:withdrawal:request"], user_id=3, username="paiol", roles=["paiol"]),
        json={"reason": "Pedido do paiol.", "lines": [{"item_id": a_id, "from_location_id": a_loc, "quantity": 1}]},
    ).json()
    denied = client.post(f"/inventory/withdrawals/{own['id']}/approve", headers=PAIOL, json={"reason": "Próprio."})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "self_decision_denied"


def test_patrimonio_gerado_unico_e_imutavel(client: TestClient) -> None:
    # Patrimônio só vale para permanentes; consumível não recebe número (ver test_auth_inventory_contract).
    first_id, _ = _item(client, quantity=1, item_type="permanent_component")
    second_id, _ = _item(client, quantity=1, item_type="permanent_component")
    first = client.get(f"/inventory/items/{first_id}", headers=ADMIN).json()["patrimony_number"]
    second = client.get(f"/inventory/items/{second_id}", headers=ADMIN).json()["patrimony_number"]
    assert first.startswith("REM-") and len(first) == 10
    assert int(second[4:]) == int(first[4:]) + 1

    base = {"item_type": "permanent_component", "name": "Plaqueta", "category_name": "Fluxo", "location_name": "Paiol fluxo", "unit": "un"}
    assert client.post("/inventory/items", headers=ADMIN, json={**base, "patrimony_number": "rem-999999"}).status_code == 400
    plaqueta = f"PAT-{uuid.uuid4().hex[:8]}"
    assert client.post("/inventory/items", headers=ADMIN, json={**base, "patrimony_number": f" {plaqueta} "}).json()["patrimony_number"] == plaqueta
    assert client.post("/inventory/items", headers=ADMIN, json={**base, "patrimony_number": plaqueta}).status_code == 409

    edited = client.patch(f"/inventory/items/{first_id}", headers=ADMIN, json={"patrimony_number": "OUTRO", "reason": "Teste."})
    assert edited.status_code == 200, edited.text
    assert edited.json()["patrimony_number"] == first


def test_recebimento_por_nota_vincula_pedido_de_aquisicao(client: TestClient) -> None:
    item_id, location_id = _item(client, quantity=0, item_type="consumable")
    need = client.post(
        "/inventory/acquisitions",
        headers=ADMIN,
        json={"item_id": item_id, "quantity": 5, "priority": "media", "reason": "Repor estoque do item."},
    )
    assert need.status_code == 201, need.text
    need_id = need.json()["id"]

    invoice_id = str(uuid.uuid4())
    receipt = client.post(
        "/inventory/receipts",
        headers=ADMIN,
        json={
            "origin": "compra",
            "location_id": location_id,
            "invoice_id": invoice_id,
            "need_id": need_id,
            "lines": [{"item_id": item_id, "quantity": 3}],
        },
    )
    assert receipt.status_code == 201, receipt.text

    detail = client.get(f"/inventory/receipts/invoices/{invoice_id}", headers=ADMIN)
    assert detail.status_code == 200, detail.text
    assert detail.json()["acquisition_need_id"] == need_id

    needs = client.get("/inventory/acquisitions", headers=ADMIN).json()["items"]
    linked = next(entry for entry in needs if entry["id"] == need_id)
    assert linked["received_quantity"] == 3


def test_recebimento_com_data_informada_entra_no_relatorio_do_mes(client: TestClient) -> None:
    item_id, location_id = _item(client, quantity=0, item_type="consumable")
    invoice_id = str(uuid.uuid4())
    receipt = client.post(
        "/inventory/receipts",
        headers=ADMIN,
        json={
            "origin": "compra",
            "location_id": location_id,
            "invoice_id": invoice_id,
            "received_date": "2026-03-31",
            "lines": [{"item_id": item_id, "quantity": 2}],
        },
    )
    assert receipt.status_code == 201, receipt.text

    march = client.get(
        "/inventory/receipts/invoices", headers=ADMIN, params={"date_from": "2026-03-01", "date_to": "2026-03-31"}
    ).json()["items"]
    assert any(entry["id"] == invoice_id for entry in march)

    april = client.get(
        "/inventory/receipts/invoices", headers=ADMIN, params={"date_from": "2026-04-01", "date_to": "2026-04-30"}
    ).json()["items"]
    assert all(entry["id"] != invoice_id for entry in april)


def test_sincroniza_plataformas_pnboia(client: TestClient, monkeypatch) -> None:
    from app.routers import platforms as platforms_router

    payloads = [
        {
            "name": "Boia PNBOIA Teste 99",
            "platform_type": "boia",
            "manufacturer": "Axys",
            "model": "3M",
            "operational_status": "em_operacao",
            "description": "Boia de teste da API.",
            "external_id": 99,
            "metadata_error": None,
        }
    ]
    monkeypatch.setattr(platforms_router, "fetch_platform_payloads", lambda **_: payloads)
    monkeypatch.setitem(platforms_router.settings.__dict__, "pnboia_token", "token-so-do-teste")
    monkeypatch.setitem(platforms_router.settings.__dict__, "pnboia_base_url", "http://api-externa-falsa.invalid")

    preview = client.get("/platforms/pnboia/preview", headers=ADMIN)
    assert preview.status_code == 200, preview.text
    item = preview.json()["items"][0]
    assert item["name"] == "Boia PNBOIA Teste 99"
    assert item["exists"] is False

    confirmed = {"name": "Boia PNBOIA Teste 99", "platform_type": "boia", "manufacturer": "Axys", "model": "3M", "operational_status": "em_operacao", "description": "Boia de teste da API."}
    sync = client.post("/platforms/pnboia/sync", headers=ADMIN, json={"platforms": [confirmed]})
    assert sync.status_code == 200, sync.text
    assert sync.json() == {"created": 1, "updated": 0}

    listed = client.get("/platforms", headers=ADMIN, params={"active_only": True}).json()["items"]
    assert any(platform["name"] == "Boia PNBOIA Teste 99" for platform in listed)

    assert client.get("/platforms/pnboia/preview", headers=ADMIN).json()["items"][0]["exists"] is True

    # Existente: muda status, mas não apaga a descrição já gravada; excluída é restaurada, sem 500.
    platform_id = next(p["id"] for p in listed if p["name"] == "Boia PNBOIA Teste 99")
    assert client.request("DELETE", f"/platforms/{platform_id}", headers=ADMIN, json={"reason": "Teste de exclusão."}).status_code == 200
    poorer = {**confirmed, "operational_status": "manutencao", "description": "Resumo sem metadados."}
    sync2 = client.post("/platforms/pnboia/sync", headers=ADMIN, json={"platforms": [poorer]})
    assert sync2.status_code == 200, sync2.text
    assert sync2.json() == {"created": 0, "updated": 1}
    restored = client.get(f"/platforms/{platform_id}", headers=ADMIN).json()
    assert restored["operational_status"] == "manutencao"
    assert restored["description"] == "Boia de teste da API."

    # Sem metadados, fabricante/modelo iguais ao tipo não viram dado.
    payloads[0].update(manufacturer="BOIA", model="BOIA")
    item = client.get("/platforms/pnboia/preview", headers=ADMIN).json()["items"][0]
    assert item["manufacturer"] is None and item["model"] is None
