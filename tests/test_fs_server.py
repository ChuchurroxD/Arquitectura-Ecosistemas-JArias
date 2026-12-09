"""Pruebas de seguridad y de herramientas del servidor MCP de archivos (mcp_servers/fs_server.py)."""
import importlib.util
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

RAIZ_REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("fs_server", RAIZ_REPO / "mcp_servers" / "fs_server.py")
fs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs)


# --- Ejercicio 3.4: _ruta_segura ---

@pytest.mark.parametrize("ruta", [
    "../x",                # sale del proyecto
    "docs/../../x",        # sale del proyecto dando un rodeo
    "/etc/passwd",         # ruta absoluta
    ".env",                # secreto
    ".git/config",         # carpeta interna de git
    "data/cafe.db",        # datos
])
def test_ruta_bloqueada(ruta):
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs._ruta_segura(ruta)


def test_ruta_permitida():
    assert fs._ruta_segura("AGENTS.md") == RAIZ_REPO / "AGENTS.md"


# --- Herramientas sobre una carpeta temporal (no tocan el repositorio) ---

@pytest.fixture()
def raiz(tmp_path, monkeypatch):
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0001-stack.md").write_text("# ADR-0001\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("x = 1\nCLAVE_BUSCADA = 2\n", encoding="utf-8")
    (tmp_path / ".env").write_text("CLAVE_BUSCADA=secreta\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "nota.md").write_text("CLAVE_BUSCADA en data\n", encoding="utf-8")
    monkeypatch.setattr(fs, "RAIZ", tmp_path)
    return tmp_path


def test_contar_lineas(raiz):  # Ejercicio 3.1
    assert fs.contar_lineas("app.py") == 2


def test_contar_lineas_respeta_bloqueos(raiz):
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs.contar_lineas(".env")


def test_buscar_texto_no_entra_en_bloqueados(raiz):  # Ejercicio 3.3
    assert fs.buscar_texto("clave_buscada") == ["app.py:2: CLAVE_BUSCADA = 2"]


def test_buscar_texto_corta_en_30(raiz):
    (raiz / "muchas.md").write_text("aguja\n" * 50, encoding="utf-8")
    assert len(fs.buscar_texto("aguja")) == fs.MAX_COINCIDENCIAS


def test_lista_adr(raiz):  # Ejercicio 3.5
    assert fs.lista_adr() == "0001-stack.md"


def test_guardar_nota(raiz):  # Ejercicio 3.6
    assert fs.guardar_nota("idea-1", "hola") == "Nota guardada en docs/notas/idea-1.md"
    assert (raiz / "docs" / "notas" / "idea-1.md").read_text(encoding="utf-8") == "hola"


def test_guardar_nota_no_sobrescribe(raiz):
    fs.guardar_nota("idea-1", "primera")
    with pytest.raises(ToolError, match="ya existe"):
        fs.guardar_nota("idea-1", "segunda")
    assert (raiz / "docs" / "notas" / "idea-1.md").read_text(encoding="utf-8") == "primera"


@pytest.mark.parametrize("nombre", ["../hack", "notas/x", "Mayus", "con espacio", "", "a" * 41])
def test_guardar_nota_nombre_invalido(raiz, nombre):
    with pytest.raises(ToolError, match="Nombre inválido"):
        fs.guardar_nota(nombre, "x")


def test_guardar_nota_demasiado_larga(raiz):
    with pytest.raises(ToolError, match="supera"):
        fs.guardar_nota("larga", "x" * (fs.MAX_NOTA + 1))
