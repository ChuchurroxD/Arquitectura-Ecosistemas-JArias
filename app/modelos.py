"""Contratos (Pydantic) de la API. Son la 'especificación' que lee el agente."""
from typing import Literal

from pydantic import BaseModel, Field

Estado = Literal["pendiente", "pagado", "entregado", "anulado"]


class Producto(BaseModel):
    id: int
    nombre: str
    categoria: str
    precio: float
    stock: int


class Disponibilidad(BaseModel):
    disponible: bool
    stock: int


class ItemPedido(BaseModel):
    producto_id: int
    cantidad: int = Field(gt=0, le=20)


class PedidoNuevo(BaseModel):
    cliente_id: int
    items: list[ItemPedido] = Field(min_length=1)


class Pedido(BaseModel):
    id: int
    cliente_id: int
    estado: str
    total: float


class PedidoResumen(Pedido):
    """Fila del listado de pedidos: añade el nombre del cliente y la fecha (UTC)."""
    cliente: str
    fecha: str


class LineaPedido(BaseModel):
    producto_id: int
    producto: str
    cantidad: int
    precio_unitario: float
    subtotal: float


class Cliente(BaseModel):
    id: int
    nombre: str
    email: str


class CambioEstado(BaseModel):
    estado: Estado
