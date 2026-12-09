"""Pruebas del servidor MCP de base de datos (mcp_servers/db_server.py).

Usan una base temporal y una auditoría temporal: no tocan data/ ni logs/.
"""
import importlib.util
import json
from pathlib import Path

import httpx
import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

RAIZ_REPO = Path(__file__).resolve().parent.parent


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


dbs = _cargar("db_server", RAIZ_REPO / "mcp_servers" / "db_server.py")
crear_db = _cargar("crear_db", RAIZ_REPO / "scripts" / "crear_db.py")


@pytest.fixture()
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def base(tmp_path, monkeypatch):
    db = tmp_path / "cafe.db"
    crear_db.crear(db)
    monkeypatch.setattr(dbs, "DB", db)
    monkeypatch.setattr(dbs, "AUDITORIA", tmp_path / "logs" / "auditoria.jsonl")
    return tmp_path


def _auditoria(base: Path) -> list[dict]:
    lineas = (base / "logs" / "auditoria.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(linea) for linea in lineas]


def _texto(resultado) -> str:
    return "\n".join(getattr(b, "text", "") for b in resultado.content)


# --- Ejercicio 4.5: el servidor por el protocolo MCP, con el cliente en memoria ---

@pytest.mark.anyio
async def test_lista_de_tablas():
    async with Client(dbs.mcp) as cliente:
        r = await cliente.call_tool("listar_tablas", {})
    assert not r.is_error
    for tabla in ["categorias", "productos", "clientes", "pedidos", "detalle_pedido"]:
        assert tabla in _texto(r)


@pytest.mark.anyio
async def test_consulta_valida():
    async with Client(dbs.mcp) as cliente:
        r = await cliente.call_tool("consulta_sql", {"sql": "SELECT nombre FROM productos WHERE id = 1"})
    assert not r.is_error
    assert "Espresso" in _texto(r)


@pytest.mark.anyio
@pytest.mark.parametrize(("sql", "mensaje"), [
    ("DROP TABLE productos", "Solo se permiten consultas SELECT"),
    ("SELECT 1; DROP TABLE productos", "Solo se permite una sentencia por consulta"),
    ("WITH x AS (SELECT 1) DELETE FROM productos", "not authorized"),
])
async def test_ataques_bloqueados(sql, mensaje, base):
    async with Client(dbs.mcp) as cliente:
        r = await cliente.call_tool("consulta_sql", {"sql": sql})
        sigue = await cliente.call_tool("consulta_sql", {"sql": "SELECT count(*) AS n FROM productos"})
    assert r.is_error
    assert mensaje in _texto(r)
    assert '"n": 8' in _texto(sigue)  # la tabla sigue intacta
    assert _auditoria(base)[0]["entrada"] == {"sql": sql}  # el ataque quedó auditado


# --- Ejercicio 4.2: herramienta predefinida ---

def test_ventas_por_producto(base):
    ventas = dbs.ventas_por_producto()
    assert len(ventas) == 8  # incluye los productos sin ventas
    assert set(ventas[0]) == {"nombre", "unidades", "ingresos"}
    unidades = [v["unidades"] for v in ventas]
    assert unidades == sorted(unidades, reverse=True)
    assert _auditoria(base)[-1]["herramienta"] == "ventas_por_producto"


def test_ventas_por_producto_excluye_anulados(base):
    antes = {v["nombre"]: v["unidades"] for v in dbs.ventas_por_producto()}
    con = __import__("sqlite3").connect(dbs.DB)
    with con:
        con.execute("INSERT INTO pedidos(cliente_id, estado, total) VALUES (1, 'anulado', 70)")
        pid = con.execute("SELECT max(id) FROM pedidos").fetchone()[0]
        con.execute("INSERT INTO detalle_pedido(pedido_id, producto_id, cantidad, precio_unitario) "
                    "VALUES (?, 1, 10, 7.0)", (pid,))
    con.close()
    despues = {v["nombre"]: v["unidades"] for v in dbs.ventas_por_producto()}
    assert despues == antes


# --- Ejercicio 4.3: enmascarar emails ---

@pytest.mark.parametrize(("valor", "esperado"), [
    ("ana@ejemplo.com", "a***@ejemplo.com"),
    ("x@ejemplo.com", "x***@ejemplo.com"),
    ("Ana Torres", "Ana Torres"),
    (7.5, 7.5),
    (None, None),
])
def test_enmascarar(valor, esperado):
    assert dbs._enmascarar(valor) == esperado


def test_consulta_sql_enmascara_emails():
    filas = dbs.consulta_sql("SELECT nombre, email FROM clientes ORDER BY id")
    assert filas[0] == {"nombre": "Ana Torres", "email": "a***@ejemplo.com"}
    assert all("***@" in f["email"] for f in filas)


# --- Ejercicio 4.4: anular_pedido a través de la API ---

class _RespuestaFalsa:
    def __init__(self, status_code: int, cuerpo: dict):
        self.status_code = status_code
        self._cuerpo = cuerpo

    def json(self):
        return self._cuerpo


def test_anular_pedido_llama_a_la_api(base, monkeypatch):
    llamadas = []

    def patch_falso(url, json, timeout):
        llamadas.append((url, json))
        return _RespuestaFalsa(200, {"id": 3, "estado": "anulado"})

    monkeypatch.setattr(dbs.httpx, "patch", patch_falso)
    assert dbs.anular_pedido(3, "El cliente canceló por teléfono")["estado"] == "anulado"
    assert llamadas == [(f"{dbs.API}/pedidos/3/estado", {"estado": "anulado"})]
    auditado = _auditoria(base)[-1]
    assert auditado["entrada"]["motivo"] == "El cliente canceló por teléfono"
    assert auditado["resultado"] == "HTTP 200"


def test_anular_pedido_exige_motivo(base, monkeypatch):
    monkeypatch.setattr(dbs.httpx, "patch", lambda *a, **k: pytest.fail("no debe llamar a la API"))
    with pytest.raises(ToolError, match="mínimo 10"):
        dbs.anular_pedido(3, "  corto   ")
    assert _auditoria(base)[-1]["resultado"] == "bloqueado: motivo demasiado corto"


def test_anular_pedido_409(monkeypatch):
    monkeypatch.setattr(dbs.httpx, "patch", lambda *a, **k: _RespuestaFalsa(
        409, {"detail": "No se puede pasar de entregado a anulado"}))
    with pytest.raises(ToolError, match="409.*entregado a anulado"):
        dbs.anular_pedido(1, "Pedido duplicado por error")


def test_anular_pedido_sin_api(monkeypatch):
    def caida(*a, **k):
        raise httpx.ConnectError("sin conexión")

    monkeypatch.setattr(dbs.httpx, "patch", caida)
    with pytest.raises(ToolError, match="no responde"):
        dbs.anular_pedido(3, "El cliente canceló por teléfono")


# --- Ejercicio 4.6: cortar consultas que tardan demasiado ---

def test_consulta_lenta_se_cancela(base, monkeypatch):
    monkeypatch.setattr(dbs, "MAX_SEGUNDOS", 0.2)
    tablas = ", ".join(f"productos t{i}" for i in range(10))  # 8^10 combinaciones
    with pytest.raises(ToolError, match="se canceló"):
        dbs.consulta_sql(f"SELECT count(*) FROM {tablas}")
    assert _auditoria(base)[-1]["resultado"].startswith("cancelado")


def test_recursiva_bloqueada_por_el_autorizador():
    sql = "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT count(*) FROM r"
    with pytest.raises(ToolError, match="not authorized"):
        dbs.consulta_sql(sql)
