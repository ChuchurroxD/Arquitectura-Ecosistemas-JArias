"""Pruebas de la fragmentación y de la búsqueda híbrida (ejercicios 5.2, 5.3 y 5.4).

Solo prueban funciones puras: no necesitan el modelo de embeddings ni el índice.
Se omiten si no se instaló el grupo opcional rag (poetry install --with rag).
"""
import pytest

pytest.importorskip("chromadb")

from rag.buscar import buscar, combinar
from rag.indexar import fragmentos_markdown, fragmentos_python, fragmentos_sql

ESQUEMA = """-- comentario
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY,
    total REAL NOT NULL
);

CREATE INDEX idx_pedidos ON pedidos(id);
"""


def test_fragmentos_sql_uno_por_tabla(tmp_path):  # Ejercicio 5.3
    ruta = tmp_path / "schema.sql"
    ruta.write_text(ESQUEMA, encoding="utf-8")
    frag = fragmentos_sql(ruta)
    assert [(f["nombre"], f["tipo"], f["inicio"], f["fin"]) for f in frag] == [
        ("clientes", "sql", 4, 7), ("pedidos", "sql", 9, 12)]
    assert frag[1]["texto"].endswith(");")
    assert "CREATE INDEX" not in frag[1]["texto"]  # el índice no se mezcla con la tabla


def test_fragmentos_python_por_funcion(tmp_path):
    ruta = tmp_path / "m.py"
    ruta.write_text("import os\n\n\n@decorador\ndef f():\n    return 1\n\n\nclass C:\n    pass\n",
                    encoding="utf-8")
    assert [(f["nombre"], f["inicio"], f["fin"]) for f in fragmentos_python(ruta)] == [
        ("f", 4, 6), ("C", 9, 10)]  # el fragmento de f empieza en su decorador


def test_fragmentos_markdown_por_seccion(tmp_path):
    ruta = tmp_path / "d.md"
    ruta.write_text("intro\n# Uno\ntexto\n## Dos\nmás\n", encoding="utf-8")
    assert [f["nombre"] for f in fragmentos_markdown(ruta)] == ["intro", "Uno", "Dos"]  # el bloque inicial toma su primera línea


def test_buscar_rechaza_tipo_desconocido():  # Ejercicio 5.2
    with pytest.raises(ValueError, match="tipo debe ser"):
        buscar("stock", tipo="java")


def _hit(ruta, inicio, distancia=0.5):
    return {"ruta": ruta, "inicio": inicio, "fin": inicio + 1, "nombre": "x",
            "distancia": distancia, "fragmento": ""}


def test_combinar_ordena_ambos_semantico_exacto():  # Ejercicio 5.4
    semanticos = [_hit("a.py", 1), _hit("b.py", 1), _hit("c.py", 1)]
    exactos = [_hit("d.py", 1, None), _hit("b.py", 1, None)]
    resultado = combinar(semanticos, exactos, n=10)
    assert [(h["ruta"], h["origen"]) for h in resultado] == [
        ("b.py", "ambos"), ("a.py", "semántico"), ("c.py", "semántico"), ("d.py", "exacto")]


def test_combinar_respeta_n():
    assert len(combinar([_hit("a.py", 1), _hit("b.py", 1)], [_hit("c.py", 1)], n=2)) == 2
