"""Pruebas de la pantalla Streamlit contra la API real (TestClient) y una base temporal."""
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.main import app
from scripts.crear_db import crear

SCRIPT = str(Path(__file__).resolve().parent.parent / "ui" / "streamlit_app.py")
API = "http://api.test"


@pytest.fixture()
def pantalla(tmp_path, monkeypatch):
    """La pantalla llama a httpx.request; la redirigimos a la app FastAPI en memoria."""
    db = tmp_path / "ui.db"
    monkeypatch.setenv("CAFE_DB", str(db))
    monkeypatch.setenv("CAFE_API", API)
    crear(db)
    api = TestClient(app)
    monkeypatch.setattr(httpx, "request",
                        lambda metodo, url, timeout=None, **kw: api.request(
                            metodo, url.removeprefix(API), **kw))
    return AppTest.from_file(SCRIPT, default_timeout=15).run()


def test_muestra_catalogo_y_categorias(pantalla):
    assert not pantalla.exception
    assert pantalla.button(key="add_1").label == "Agregar"
    assert pantalla.segmented_control[0].options == ["Todas", "Bebidas frías", "Café", "Pastelería"]


def test_pedido_con_varios_productos(pantalla):
    pantalla.button(key="add_1").click().run()  # Espresso 7.0
    pantalla.button(key="add_1").click().run()  # x2
    pantalla.button(key="add_7").click().run()  # Croissant 6.5
    assert pantalla.metric[0].value == "S/ 20.50"
    pantalla.button(key="confirmar").click().run()
    assert not pantalla.exception
    assert "Total S/ 20.50" in pantalla.success[0].value
    assert pantalla.metric == []  # el carrito quedó vacío


def test_error_de_la_api_se_muestra_sin_romper(pantalla):
    pantalla.button(key="add_1").click().run()
    pantalla.number_input(key="cliente_id").set_value(99).run()  # cliente inexistente
    pantalla.button(key="confirmar").click().run()
    assert not pantalla.exception
    assert pantalla.error[0].value == "Cliente no encontrado"


def test_sin_api_muestra_mensaje(monkeypatch):
    monkeypatch.setenv("CAFE_API", "http://127.0.0.1:9")  # puerto cerrado
    at = AppTest.from_file(SCRIPT, default_timeout=15).run()
    assert not at.exception
    assert "No se pudo conectar" in at.error[0].value


# --- Pestaña "Pedidos" ---
# Datos de prueba: 1 Ana entregado, 2 Luis pagado, 3 María pendiente, 4 Ana entregado.

def test_pedidos_muestra_listado_y_detalle(pantalla):
    assert pantalla.dataframe[0].value["id"].tolist() == [4, 3, 2, 1]
    pantalla.selectbox(key="pedido_sel").set_value(1).run()
    textos = " ".join(m.value for m in pantalla.markdown)
    assert "2 × Capuchino" in textos and "2 × Croissant" in textos
    assert "Estado final" in " ".join(c.value for c in pantalla.caption)


def test_pedidos_filtra_por_estado(pantalla):
    pantalla.segmented_control(key="filtro_estado").set_value("pendiente").run()
    assert pantalla.dataframe[0].value["id"].tolist() == [3]


def test_pedidos_cambia_estado(pantalla):
    pantalla.selectbox(key="pedido_sel").set_value(3).run()  # pendiente
    pantalla.button(key="estado_pagado").click().run()
    assert not pantalla.exception
    assert pantalla.success[0].value == "Pedido #3 ahora está pagado."
    assert pantalla.button(key="estado_entregado")  # ahora ofrece el siguiente paso


def test_pedido_nuevo_queda_seleccionado_en_pedidos(pantalla):
    pantalla.button(key="add_7").click().run()
    pantalla.button(key="confirmar").click().run()
    assert pantalla.selectbox(key="pedido_sel").value == 5
    assert pantalla.dataframe[0].value["id"].tolist()[0] == 5
