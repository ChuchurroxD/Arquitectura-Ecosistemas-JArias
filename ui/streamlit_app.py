"""Pantalla de CaféDMC. Consume la API (no toca la base directamente).

Dos pestañas:
- Nuevo pedido: catálogo en tarjetas y carrito (una línea por producto, sin repetidos).
- Pedidos: listado filtrable por estado y detalle con acciones de cambio de estado.
"""
import os

import httpx
import streamlit as st

API = os.environ.get("CAFE_API", "http://127.0.0.1:8000")
MAX_POR_LINEA = 20  # mismo límite que ItemPedido.cantidad en app/modelos.py
ESTADOS = ["pendiente", "pagado", "entregado", "anulado"]
COLOR_ESTADO = {"pendiente": "orange", "pagado": "blue", "entregado": "green", "anulado": "gray"}
# Acciones que ofrece la pantalla; la API (TRANSICIONES en app/pedidos.py) es quien decide.
ACCIONES = {
    "pendiente": [("pagado", "Marcar pagado"), ("anulado", "Anular")],
    "pagado": [("entregado", "Marcar entregado"), ("anulado", "Anular")],
}

st.set_page_config(page_title="CaféDMC", page_icon="☕", layout="wide")
st.markdown(
    """
    <style>
      #MainMenu, footer, header [data-testid="stToolbar"] {visibility: hidden;}
      .block-container {padding-top: 2rem; max-width: 1100px;}
      .precio {font-size: 1.25rem; font-weight: 600; margin: .25rem 0 0;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Acceso a la API ----------
def llamar(metodo: str, ruta: str, **kwargs) -> tuple[object | None, str | None]:
    """Devuelve (datos, None) si todo va bien o (None, mensaje) si falla. Nunca lanza."""
    try:
        r = httpx.request(metodo, f"{API}{ruta}", timeout=5, **kwargs)
    except httpx.HTTPError:
        return None, f"No se pudo conectar con la API en {API}."
    if r.is_success:
        return r.json(), None
    try:
        detalle = r.json().get("detail")
    except ValueError:  # p. ej. un 500 en texto plano
        detalle = None
    if isinstance(detalle, list):  # 422 de Pydantic
        detalle = "Datos inválidos."
    return None, detalle or f"La API respondió con error {r.status_code}."


def soles(monto: float) -> str:
    return f"S/ {monto:,.2f}"


def mostrar_aviso(clave: str) -> None:
    aviso = st.session_state.pop(clave, None)
    if aviso:
        (st.success if aviso[0] == "ok" else st.error)(aviso[1])


# ---------- Carrito ----------
# carrito: lista de producto_id; la cantidad vive en st.session_state[f"cant_{id}"]
st.session_state.setdefault("carrito", [])


def agregar(pid: int, tope: int) -> None:
    clave = f"cant_{pid}"
    if pid in st.session_state.carrito:
        st.session_state[clave] = min(st.session_state[clave] + 1, tope)
    else:
        st.session_state.carrito.append(pid)
        st.session_state[clave] = 1


def quitar(pid: int) -> None:
    st.session_state.carrito.remove(pid)
    st.session_state.pop(f"cant_{pid}", None)


def vaciar() -> None:
    for pid in list(st.session_state.carrito):
        quitar(pid)


def confirmar(cliente_id: int) -> None:
    items = [{"producto_id": pid, "cantidad": int(st.session_state[f"cant_{pid}"])}
             for pid in st.session_state.carrito]
    pedido, error = llamar("POST", "/pedidos", json={"cliente_id": cliente_id, "items": items})
    if error:
        st.session_state.aviso_carrito = ("error", error)
    else:
        vaciar()
        st.session_state.pedido_sel = pedido["id"]  # queda seleccionado en "Pedidos"
        st.session_state.aviso_carrito = (
            "ok", f"Pedido #{pedido['id']} registrado · Total {soles(pedido['total'])}")


def cambiar_estado(pedido_id: int, nuevo: str) -> None:
    _, error = llamar("PATCH", f"/pedidos/{pedido_id}/estado", json={"estado": nuevo})
    st.session_state.aviso_pedidos = (
        ("error", error) if error else ("ok", f"Pedido #{pedido_id} ahora está {nuevo}."))


# ---------- Datos ----------
productos, error = llamar("GET", "/productos")

st.title("☕ CaféDMC")
if error:
    st.error(error)
    st.caption("Arranca la API con `poetry run uvicorn app.main:app --reload` y recarga la página.")
    st.stop()

por_id = {p["id"]: p for p in productos}
for pid in [p for p in st.session_state.carrito if p not in por_id]:
    quitar(pid)  # el producto salió del catálogo

tab_nuevo, tab_pedidos = st.tabs(["Nuevo pedido", "Pedidos"])

# ========== Pestaña: Nuevo pedido ==========
with tab_nuevo:
    catalogo, carrito = st.columns([2, 1], gap="large")

    with catalogo:
        categorias = ["Todas", *sorted({p["categoria"] for p in productos})]
        filtro = st.segmented_control("Categoría", categorias, default="Todas",
                                      label_visibility="collapsed", key="filtro_cat") or "Todas"
        visibles = [p for p in productos if filtro == "Todas" or p["categoria"] == filtro]

        if not visibles:
            st.caption("No hay productos en esta categoría.")
        for fila in range(0, len(visibles), 3):
            for col, p in zip(st.columns(3), visibles[fila:fila + 3], strict=False):
                with col.container(border=True):
                    st.markdown(f"**{p['nombre']}**")
                    st.caption(p["categoria"])
                    st.markdown(f"<p class='precio'>{soles(p['precio'])}</p>",
                                unsafe_allow_html=True)
                    st.caption(f"{p['stock']} disponibles" if p["stock"] > 0 else ":red[Agotado]")
                    st.button("Agregar", key=f"add_{p['id']}", width="stretch",
                              disabled=p["stock"] == 0, on_click=agregar,
                              args=(p["id"], min(p["stock"], MAX_POR_LINEA)))

    with carrito:
        st.subheader("Tu pedido")
        mostrar_aviso("aviso_carrito")

        if not st.session_state.carrito:
            st.caption("Agrega productos desde el catálogo.")
        else:
            total = 0.0
            for pid in st.session_state.carrito:
                p = por_id[pid]
                nombre, cant, borrar = st.columns([3, 2, 1], vertical_alignment="center")
                nombre.markdown(f"{p['nombre']}  \n:gray[{soles(p['precio'])}]")
                cant.number_input("Cantidad", key=f"cant_{pid}", min_value=1,
                                  max_value=max(1, min(p["stock"], MAX_POR_LINEA)),
                                  label_visibility="collapsed")
                borrar.button("✕", key=f"del_{pid}", on_click=quitar, args=(pid,),
                              help="Quitar del pedido")
                total += p["precio"] * st.session_state[f"cant_{pid}"]

            st.divider()
            st.metric("Total estimado", soles(total))
            cliente_id = st.number_input("ID de cliente", min_value=1, value=1, step=1,
                                         key="cliente_id")
            st.button("Confirmar pedido", key="confirmar", type="primary", width="stretch",
                      on_click=confirmar, args=(int(cliente_id),))
            st.button("Vaciar", key="vaciar", width="stretch", on_click=vaciar)
            st.caption("El total final lo calcula la API al confirmar.")

# ========== Pestaña: Pedidos ==========
with tab_pedidos:
    mostrar_aviso("aviso_pedidos")
    filtro_estado = st.segmented_control(
        "Estado", ["Todos", *ESTADOS], default="Todos", key="filtro_estado",
        format_func=str.capitalize, label_visibility="collapsed") or "Todos"
    params = {} if filtro_estado == "Todos" else {"estado": filtro_estado}
    pedidos, error = llamar("GET", "/pedidos", params=params)

    if error:
        st.error(error)
    elif not pedidos:
        st.caption("No hay pedidos con este estado.")
    else:
        listado, detalle = st.columns([3, 2], gap="large")

        with listado:
            cobrado = sum(p["total"] for p in pedidos if p["estado"] != "anulado")
            st.caption(f"{len(pedidos)} pedidos · {soles(cobrado)} sin contar anulados")
            st.dataframe(
                # estado como lista de un elemento: así se pinta como badge de color
                [{**p, "fecha": p["fecha"][:16], "estado": [p["estado"]]} for p in pedidos],
                hide_index=True, width="stretch",
                column_order=["id", "fecha", "cliente", "estado", "total"],
                column_config={
                    "id": st.column_config.NumberColumn("#", format="%d", width="small"),
                    "fecha": st.column_config.TextColumn("Fecha (UTC)"),
                    "cliente": st.column_config.TextColumn("Cliente"),
                    "estado": st.column_config.MultiselectColumn(
                        "Estado", options=ESTADOS, format_func=str.capitalize,
                        color=[COLOR_ESTADO[e] for e in ESTADOS]),
                    "total": st.column_config.NumberColumn("Total", format="S/ %.2f"),
                },
            )

        with detalle, st.container(border=True):
            por_pedido = {p["id"]: p for p in pedidos}
            if st.session_state.get("pedido_sel") not in por_pedido:
                st.session_state.pedido_sel = pedidos[0]["id"]
            sel = st.selectbox(
                "Pedido", list(por_pedido), key="pedido_sel",
                format_func=lambda i: f"#{i} · {por_pedido[i]['cliente']}")
            pedido = por_pedido[sel]

            cab, est = st.columns([3, 2], vertical_alignment="center")
            cab.markdown(f"**Pedido #{pedido['id']}**  \n:gray[{pedido['fecha'][:16]} UTC]")
            with est:
                st.badge(pedido["estado"].capitalize(), color=COLOR_ESTADO[pedido["estado"]])

            items, error = llamar("GET", f"/pedidos/{sel}/items")
            if error:
                st.error(error)
            else:
                for it in items:
                    izq, der = st.columns([3, 1])
                    izq.markdown(f"{it['cantidad']} × {it['producto']}  \n"
                                 f":gray[{soles(it['precio_unitario'])} c/u]")
                    der.markdown(f"<div style='text-align:right'>{soles(it['subtotal'])}</div>",
                                 unsafe_allow_html=True)
            st.divider()
            st.markdown(f"**Total** <span style='float:right'>**{soles(pedido['total'])}**"
                        "</span>", unsafe_allow_html=True)

            acciones = ACCIONES.get(pedido["estado"], [])
            if acciones:
                for col, (nuevo, etiqueta) in zip(st.columns(len(acciones)), acciones,
                                                 strict=True):
                    col.button(etiqueta, key=f"estado_{nuevo}", width="stretch",
                               type="primary" if nuevo != "anulado" else "secondary",
                               on_click=cambiar_estado, args=(pedido["id"], nuevo))
            else:
                st.caption("Estado final: ya no admite cambios.")
