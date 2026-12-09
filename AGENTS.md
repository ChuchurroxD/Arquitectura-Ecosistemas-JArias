# AGENTS.md · CaféDMC

## 1. Qué es el sistema
Sistema de pedidos de una cafetería: catálogo de productos, clientes y pedidos con validación de stock y cálculo del total.
API FastAPI + pantalla Streamlit + base SQLite, gestionado con Poetry (`package-mode = false`, es una aplicación, no una librería).

## 2. Comandos exactos
- Instalar: `poetry install --with rag` (el grupo opcional `rag` trae Chroma; sin él no funciona `cafe-contexto`)
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Crear la base con datos de prueba: `poetry run python scripts/crear_db.py` (`--reset` la borra y la recrea)
- Levantar la API: `poetry run uvicorn app.main:app --reload` → http://127.0.0.1:8000/docs
- Levantar la pantalla (con la API corriendo, en otra terminal): `poetry run streamlit run ui/streamlit_app.py` → http://localhost:8501
- Ejecuta todo con `poetry run …`; no actives el entorno a mano ni uses `pip`.

## 3. Arquitectura
- `app/` — API FastAPI (monolito modular): `main.py`, `catalogo.py`, `pedidos.py` y `clientes.py` (un router por contexto), `modelos.py` (contratos Pydantic), `db.py` (conexión).
- `ui/` — pantalla Streamlit; solo llama a la API, nunca abre la base.
- `tests/` — pruebas con pytest; usan una base temporal (`CAFE_DB`).
- `scripts/` — utilidades (`crear_db.py`, MCP); `db/` — esquema SQLite (`schema.sql`); `mcp_servers/` — servidores MCP; `rag/` — índice Chroma (`.chroma/`, fuera de git).
- `docs/adr/` — decisiones de arquitectura (ADR), numeradas.
- `docs/` — arquitectura, diagramas y bitácora.

## 4. Reglas
- Dependencias solo con `poetry add` (desarrollo: `--group dev`); nunca `pip install`. Versiona `pyproject.toml` y `poetry.lock` juntos.
- SQL siempre parametrizado; nunca concatenes valores en una consulta.
- Cada endpoint nuevo lleva su prueba en `tests/`.
- No leas ni modifiques `.env` ni `data/`.
- No contradigas una ADR aceptada; si hace falta cambiarla, propone una nueva.
- Antes de dar una tarea por terminada: `poetry run pytest -q` y `poetry run ruff check .` sin errores.

## 5. No tocar
- `.venv/`, `poetry.lock` (solo vía Poetry), `.env`, `data/`.

## 6. Herramientas MCP
- cafe-archivos: lista, lee, cuenta líneas y busca texto (sin .env/.git/data); resource `adr://lista`; solo escribe notas nuevas en `docs/notas/` (`guardar_nota`).
- cafe-db: consultas SELECT (máx. 50 filas, 2 s, emails enmascarados), `ventas_por_producto`, esquema en `esquema://cafe`; `crear_pedido` y `anular_pedido` (motivo ≥ 10 caracteres) vía API (requiere uvicorn). Todo queda en `logs/auditoria.jsonl`.
- cafe-contexto: `buscar_codigo(consulta, tipo=python|markdown|sql)` busca por significado en código, docs y esquema. Úsalo ANTES de modificar algo que no sabes dónde está.
- Reindexar tras cambios: `poetry run python rag/indexar.py` (automático: `cp scripts/hooks/post-commit .git/hooks/ && chmod +x .git/hooks/post-commit`). Medir: `poetry run python rag/evaluar.py`
- Probar sin agente: `poetry run python scripts/probar_mcp.py mcp_servers/<servidor>.py` · Regenerar configuración: `poetry run python scripts/configurar_mcp.py`
