# AGENTS.md · CaféDMC

## 1. Qué es el sistema
Sistema de pedidos de una cafetería: catálogo de productos, clientes y pedidos con validación de stock y cálculo del total.
API FastAPI + pantalla Streamlit + base SQLite, gestionado con Poetry (`package-mode = false`, es una aplicación, no una librería).

## 2. Comandos exactos
- Instalar: `poetry install`
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Ejecuta todo con `poetry run …`; no actives el entorno a mano ni uses `pip`.

## 3. Arquitectura
- `app/` — código de la aplicación (API FastAPI).
- `tests/` — pruebas con pytest.
- `scripts/` — utilidades de soporte.
- `db/` — esquema de la base de datos SQLite.
- `docs/adr/` — decisiones de arquitectura (ADR), numeradas.
- `docs/` — arquitectura, diagramas y bitácora.

## 4. Reglas
- Dependencias solo con `poetry add` (desarrollo: `poetry add --group dev`); nunca `pip install`.
- Versiona `pyproject.toml` y `poetry.lock` juntos.
- SQL siempre parametrizado; nunca concatenes valores en una consulta.
- Cada endpoint nuevo lleva su prueba en `tests/`.
- No leas ni modifiques `.env` ni `data/`.
- No contradigas una ADR aceptada; si hace falta cambiarla, propone una nueva.
- Antes de dar una tarea por terminada: `poetry run pytest -q` y `poetry run ruff check .` sin errores.

## 5. No tocar
- `.venv/`, `poetry.lock` (solo vía Poetry), `.env`, `data/`.
