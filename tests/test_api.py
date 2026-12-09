"""Pruebas de la API. Usan una base temporal para no tocar data/cafe.db."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.crear_db import crear


@pytest.fixture()
def cliente(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setenv("CAFE_DB", str(db))
    crear(db)
    return TestClient(app)


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_listar_productos(cliente):
    r = cliente.get("/productos")
    assert r.status_code == 200
    assert len(r.json()) == 8


def test_filtrar_por_categoria(cliente):
    r = cliente.get("/productos", params={"categoria": "Pastelería"})
    assert {p["nombre"] for p in r.json()} == {"Croissant", "Torta de chocolate"}


def test_producto_inexistente(cliente):
    assert cliente.get("/productos/999").status_code == 404


# --- Disponibilidad de un producto ---
# La torta (id 8) es el producto con menos stock: 20 unidades.

@pytest.mark.parametrize("cantidad, disponible", [(1, True), (20, True), (21, False)])
def test_producto_disponible(cliente, cantidad, disponible):
    r = cliente.get("/productos/8/disponible", params={"cantidad": cantidad})
    assert r.status_code == 200
    assert r.json() == {"disponible": disponible, "stock": 20}


def test_disponible_producto_inexistente(cliente):
    assert cliente.get("/productos/999/disponible", params={"cantidad": 1}).status_code == 404


@pytest.mark.parametrize("params", [{}, {"cantidad": 0}, {"cantidad": -3}, {"cantidad": "x"}])
def test_disponible_cantidad_invalida(cliente, params):
    assert cliente.get("/productos/8/disponible", params=params).status_code == 422


def test_crear_pedido_calcula_total(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 1, "cantidad": 2}, {"producto_id": 7, "cantidad": 1}]})
    assert r.status_code == 201
    assert r.json()["total"] == 20.5  # 2 x 7.0 + 1 x 6.5


def test_stock_insuficiente(cliente):
    # La torta (id 8) tiene 20 unidades en stock: 2 líneas de 15 superan el stock
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 201
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 409


def test_cantidad_maxima(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 21}]})
    assert r.status_code == 422


# --- Ejercicio 2.1: consultar un cliente ---

def test_obtener_cliente(cliente):
    r = cliente.get("/clientes/1")
    assert r.status_code == 200
    assert r.json() == {"id": 1, "nombre": "Ana Torres", "email": "ana@ejemplo.com"}


def test_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999").status_code == 404


# --- Ejercicio 2.4: historial de pedidos de un cliente ---

def test_pedidos_de_un_cliente(cliente):
    r = cliente.get("/clientes/1/pedidos")
    assert r.status_code == 200
    assert [p["id"] for p in r.json()] == [1, 4]  # Ana tiene los pedidos 1 y 4
    assert all(p["cliente_id"] == 1 for p in r.json())


def test_pedidos_de_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999/pedidos").status_code == 404


# --- Ejercicio 2.3: cambio de estado con reglas ---
# Datos de prueba: pedido 1 entregado, pedido 2 pagado, pedido 3 pendiente.

@pytest.mark.parametrize("pedido_id, nuevo", [
    (3, "pagado"),     # pendiente -> pagado
    (3, "anulado"),    # pendiente -> anulado
    (2, "entregado"),  # pagado -> entregado
    (2, "anulado"),    # pagado -> anulado
])
def test_transicion_permitida(cliente, pedido_id, nuevo):
    r = cliente.patch(f"/pedidos/{pedido_id}/estado", json={"estado": nuevo})
    assert r.status_code == 200
    assert r.json()["estado"] == nuevo
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == nuevo


@pytest.mark.parametrize("pedido_id, nuevo", [
    (3, "entregado"),  # pendiente -> entregado (se salta el pago)
    (2, "pendiente"),  # pagado -> pendiente (hacia atrás)
    (1, "anulado"),    # entregado es final
    (1, "pagado"),
])
def test_transicion_no_permitida(cliente, pedido_id, nuevo):
    antes = cliente.get(f"/pedidos/{pedido_id}").json()["estado"]
    r = cliente.patch(f"/pedidos/{pedido_id}/estado", json={"estado": nuevo})
    assert r.status_code == 409
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == antes


def test_anulado_es_final(cliente):
    assert cliente.patch("/pedidos/3/estado", json={"estado": "anulado"}).status_code == 200
    assert cliente.patch("/pedidos/3/estado", json={"estado": "pagado"}).status_code == 409


def test_estado_invalido(cliente):
    assert cliente.patch("/pedidos/3/estado", json={"estado": "cancelado"}).status_code == 422


def test_cambiar_estado_pedido_inexistente(cliente):
    assert cliente.patch("/pedidos/999/estado", json={"estado": "pagado"}).status_code == 404


# --- Listado y detalle de pedidos (pantalla "Pedidos") ---
# Datos de prueba: 1 Ana entregado, 2 Luis pagado, 3 María pendiente, 4 Ana entregado.

def test_listar_pedidos_del_mas_reciente_al_mas_antiguo(cliente):
    r = cliente.get("/pedidos")
    assert r.status_code == 200
    datos = r.json()
    assert [p["id"] for p in datos] == [4, 3, 2, 1]
    assert datos[-1]["cliente"] == "Ana Torres"
    assert datos[-1]["fecha"]


def test_listar_pedidos_filtra_por_estado(cliente):
    r = cliente.get("/pedidos", params={"estado": "entregado"})
    assert [p["id"] for p in r.json()] == [4, 1]


def test_listar_pedidos_estado_invalido(cliente):
    assert cliente.get("/pedidos", params={"estado": "cancelado"}).status_code == 422


def test_items_del_pedido(cliente):
    r = cliente.get("/pedidos/1/items")  # 2 Capuchino (10.5) + 2 Croissant (6.5)
    assert r.status_code == 200
    assert [(i["producto"], i["cantidad"], i["subtotal"]) for i in r.json()] == [
        ("Capuchino", 2, 21.0), ("Croissant", 2, 13.0)]


def test_items_de_pedido_inexistente(cliente):
    assert cliente.get("/pedidos/999/items").status_code == 404
