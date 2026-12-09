"""Contexto PEDIDOS: crea pedidos validando stock y calculando el total."""
from fastapi import APIRouter, HTTPException

from app.db import Conexion
from app.modelos import (
    CambioEstado,
    Estado,
    LineaPedido,
    Pedido,
    PedidoNuevo,
    PedidoResumen,
)

router = APIRouter(prefix="/pedidos", tags=["pedidos"])

# Transiciones de estado permitidas; entregado y anulado son estados finales.
TRANSICIONES = {
    "pendiente": {"pagado", "anulado"},
    "pagado": {"entregado", "anulado"},
    "entregado": set(),
    "anulado": set(),
}


@router.post("", response_model=Pedido, status_code=201)
def crear_pedido(datos: PedidoNuevo, con: Conexion):
    if con.execute("SELECT 1 FROM clientes WHERE id = ?", (datos.cliente_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    total = 0.0
    lineas = []
    for item in datos.items:
        prod = con.execute(
            "SELECT id, precio, stock FROM productos WHERE id = ? AND activo = 1",
            (item.producto_id,),
        ).fetchone()
        if prod is None:
            raise HTTPException(status_code=404, detail=f"Producto {item.producto_id} no existe")
        if prod["stock"] < item.cantidad:
            raise HTTPException(status_code=409, detail=f"Stock insuficiente para producto {item.producto_id}")
        total += prod["precio"] * item.cantidad
        lineas.append((item.producto_id, item.cantidad, prod["precio"]))
    with con:  # transacción: todo o nada
        cur = con.execute("INSERT INTO pedidos(cliente_id, total) VALUES (?, ?)",
                          (datos.cliente_id, round(total, 2)))
        pedido_id = cur.lastrowid
        for producto_id, cantidad, precio in lineas:
            con.execute(
                "INSERT INTO detalle_pedido(pedido_id, producto_id, cantidad, precio_unitario)"
                " VALUES (?,?,?,?)", (pedido_id, producto_id, cantidad, precio))
            con.execute("UPDATE productos SET stock = stock - ? WHERE id = ?", (cantidad, producto_id))
    return {"id": pedido_id, "cliente_id": datos.cliente_id, "estado": "pendiente",
            "total": round(total, 2)}


SQL_LISTADO = """
SELECT p.id, p.cliente_id, c.nombre AS cliente, p.fecha, p.estado, p.total
FROM pedidos p JOIN clientes c ON c.id = p.cliente_id
"""


@router.get("", response_model=list[PedidoResumen])
def listar_pedidos(con: Conexion, estado: Estado | None = None):
    """Pedidos del más reciente al más antiguo; ?estado= filtra (usa idx_pedidos_estado)."""
    if estado:
        filas = con.execute(SQL_LISTADO + " WHERE p.estado = ? ORDER BY p.id DESC",
                            (estado,)).fetchall()
    else:
        filas = con.execute(SQL_LISTADO + " ORDER BY p.id DESC").fetchall()
    return [dict(f) for f in filas]


@router.get("/{pedido_id}/items", response_model=list[LineaPedido])
def items_del_pedido(pedido_id: int, con: Conexion):
    obtener_pedido(pedido_id, con)  # 404 si el pedido no existe
    filas = con.execute(
        "SELECT d.producto_id, pr.nombre AS producto, d.cantidad, d.precio_unitario,"
        " ROUND(d.cantidad * d.precio_unitario, 2) AS subtotal"
        " FROM detalle_pedido d JOIN productos pr ON pr.id = d.producto_id"
        " WHERE d.pedido_id = ? ORDER BY d.id",
        (pedido_id,),
    ).fetchall()
    return [dict(f) for f in filas]


@router.get("/{pedido_id}", response_model=Pedido)
def obtener_pedido(pedido_id: int, con: Conexion):
    fila = con.execute("SELECT id, cliente_id, estado, total FROM pedidos WHERE id = ?",
                       (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return dict(fila)


@router.patch("/{pedido_id}/estado", response_model=Pedido)
def cambiar_estado(pedido_id: int, cambio: CambioEstado, con: Conexion):
    fila = con.execute("SELECT estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if cambio.estado not in TRANSICIONES[fila["estado"]]:
        raise HTTPException(status_code=409,
                            detail=f"No se puede pasar de {fila['estado']} a {cambio.estado}")
    with con:
        con.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (cambio.estado, pedido_id))
    return obtener_pedido(pedido_id, con)
