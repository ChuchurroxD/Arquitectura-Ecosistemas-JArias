"""Servidor MCP de ARCHIVOS: el agente puede listar y leer archivos del proyecto.

Seguridad (privilegio mínimo):
  - Solo dentro de la carpeta raíz del proyecto (bloquea ../ y rutas absolutas).
  - Nunca entrega secretos ni carpetas internas (.env, .git, .venv, data/).
  - Lectura con tamaño máximo. La única escritura es guardar_nota, limitada a docs/notas/.

IMPORTANTE: en un servidor stdio NO uses print(): stdout es el canal del protocolo.
"""
import logging
import os
import re
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

RAIZ = Path(os.environ.get("FS_RAIZ", Path(__file__).resolve().parent.parent)).resolve()
BLOQUEADOS = {".env", ".git", ".venv", "data", ".chroma", "logs", "__pycache__"}
MAX_BYTES = 100_000
SUFIJOS_BUSQUEDA = {".py", ".md"}
MAX_COINCIDENCIAS = 30
CARPETA_NOTAS = Path("docs") / "notas"
NOMBRE_NOTA = re.compile(r"^[a-z0-9-]{1,40}$")
MAX_NOTA = 5_000

# Ejercicio 3.6: anotaciones que el agente usa para decidir cuándo pedir confirmación
SOLO_LECTURA = ToolAnnotations(read_only_hint=True)
ESCRITURA_NO_DESTRUCTIVA = ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                           idempotent_hint=False)

logging.basicConfig(level=logging.INFO)  # los logs van a stderr, no a stdout
log = logging.getLogger("fs_server")

mcp = MCPServer("cafe-archivos", instructions=(
    "Lee y busca archivos del proyecto CaféDMC. Solo puede escribir notas nuevas en docs/notas/."))


def _ruta_segura(relativa: str) -> Path:
    """Convierte una ruta relativa en absoluta y verifica que siga dentro de RAIZ."""
    destino = (RAIZ / relativa).resolve()
    if not destino.is_relative_to(RAIZ):
        raise ToolError(f"Acceso denegado: '{relativa}' está fuera del proyecto")
    if BLOQUEADOS & set(destino.relative_to(RAIZ).parts):
        raise ToolError(f"Acceso denegado: '{relativa}' es una carpeta o archivo protegido")
    return destino


@mcp.tool(annotations=SOLO_LECTURA)
def listar_archivos(carpeta: str = ".") -> list[str]:
    """Lista archivos y carpetas dentro de una carpeta del proyecto (ruta relativa)."""
    base = _ruta_segura(carpeta)
    if not base.is_dir():
        raise ToolError(f"'{carpeta}' no es una carpeta")
    log.info("listar_archivos %s", carpeta)
    return sorted(
        p.name + ("/" if p.is_dir() else "")
        for p in base.iterdir()
        if p.name not in BLOQUEADOS
    )


@mcp.tool(annotations=SOLO_LECTURA)
def leer_archivo(ruta: str) -> str:
    """Devuelve el contenido de un archivo de texto del proyecto (ruta relativa)."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(f"'{ruta}' supera {MAX_BYTES} bytes; pide una parte más pequeña")
    log.info("leer_archivo %s", ruta)
    return archivo.read_text(encoding="utf-8", errors="replace")


@mcp.tool(annotations=SOLO_LECTURA)
def contar_lineas(ruta: str) -> int:
    """Devuelve el número de líneas de un archivo de texto del proyecto (ruta relativa)."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(f"'{ruta}' supera {MAX_BYTES} bytes")
    log.info("contar_lineas %s", ruta)
    return len(archivo.read_text(encoding="utf-8", errors="replace").splitlines())


@mcp.tool(annotations=SOLO_LECTURA)
def buscar_texto(patron: str) -> list[str]:
    """Busca un texto (sin distinguir mayúsculas) en los .py y .md del proyecto; máximo 30 resultados como ruta:línea: texto."""
    if not patron.strip():
        raise ToolError("El patrón de búsqueda no puede estar vacío")
    buscado = patron.lower()
    resultados: list[str] = []
    for carpeta, subcarpetas, archivos in os.walk(RAIZ):
        # Poda: nunca entra en carpetas bloqueadas (ni en .venv, que es enorme)
        subcarpetas[:] = sorted(d for d in subcarpetas if d not in BLOQUEADOS)
        for nombre in sorted(archivos):
            archivo = Path(carpeta) / nombre
            if (archivo.suffix not in SUFIJOS_BUSQUEDA or nombre in BLOQUEADOS
                    or archivo.stat().st_size > MAX_BYTES):
                continue
            relativa = archivo.relative_to(RAIZ).as_posix()
            texto = archivo.read_text(encoding="utf-8", errors="replace")
            for n, linea in enumerate(texto.splitlines(), start=1):
                if buscado in linea.lower():
                    resultados.append(f"{relativa}:{n}: {linea.strip()}")
                    if len(resultados) >= MAX_COINCIDENCIAS:
                        log.info("buscar_texto %r: corte en %d", patron, MAX_COINCIDENCIAS)
                        return resultados
    log.info("buscar_texto %r: %d coincidencias", patron, len(resultados))
    return resultados


@mcp.tool(annotations=ESCRITURA_NO_DESTRUCTIVA)
def guardar_nota(nombre: str, texto: str) -> str:
    """Guarda una nota NUEVA en docs/notas/<nombre>.md (nombre: minúsculas, números y guiones; máx. 5000 caracteres). No sobrescribe."""
    if not NOMBRE_NOTA.fullmatch(nombre):
        raise ToolError("Nombre inválido: usa solo minúsculas, números y guiones (máx. 40), sin rutas")
    if len(texto) > MAX_NOTA:
        raise ToolError(f"La nota supera {MAX_NOTA} caracteres")
    archivo = _ruta_segura(f"{CARPETA_NOTAS.as_posix()}/{nombre}.md")
    if archivo.exists():
        raise ToolError(f"La nota '{nombre}' ya existe; elige otro nombre")
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(texto, encoding="utf-8")
    log.info("guardar_nota %s (%d caracteres)", nombre, len(texto))
    return f"Nota guardada en {archivo.relative_to(RAIZ).as_posix()}"


@mcp.resource("adr://lista", mime_type="text/plain")
def lista_adr() -> str:
    """Nombres de las decisiones de arquitectura (ADR) del proyecto, una por línea."""
    return "\n".join(sorted(p.name for p in (RAIZ / "docs" / "adr").glob("*.md")))


if __name__ == "__main__":
    import sys

    if "--http" in sys.argv:  # modo remoto: http://127.0.0.1:8765/mcp
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run()  # modo local: stdio
