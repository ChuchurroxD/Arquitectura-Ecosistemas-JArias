"""Mide la búsqueda del índice: acierto@1 y acierto@3 (ejercicio 5.1).

Las mismas 3 preguntas en español y en inglés, con el archivo que debería salir.
Uso: poetry run python rag/evaluar.py            (búsqueda semántica)
     poetry run python rag/evaluar.py --hibrido  (búsqueda híbrida, ejercicio 5.4)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag.buscar import buscar, buscar_hibrido

PREGUNTAS = [
    ("es", "dónde se valida que haya stock suficiente", "app/pedidos.py"),
    ("es", "cómo se bloquean las rutas fuera del proyecto", "mcp_servers/fs_server.py"),
    ("es", "qué base de datos usamos y por qué", "docs/adr/0001-stack.md"),
    ("en", "where is the stock validated when creating an order", "app/pedidos.py"),
    ("en", "how are paths outside the project blocked", "mcp_servers/fs_server.py"),
    ("en", "which database do we use and why", "docs/adr/0001-stack.md"),
]


def evaluar(hibrido: bool = False) -> dict[str, tuple[int, int, int]]:
    """Devuelve, por idioma, (aciertos@1, aciertos@3, total) e imprime cada pregunta."""
    funcion = buscar_hibrido if hibrido else buscar
    resultados: dict[str, list[int]] = {}
    for idioma, pregunta, esperado in PREGUNTAS:
        rutas = [h["ruta"] for h in funcion(pregunta, n=3)]
        en1, en3 = rutas[:1] == [esperado], esperado in rutas
        a1, a3, total = resultados.setdefault(idioma, [0, 0, 0])
        resultados[idioma] = [a1 + en1, a3 + en3, total + 1]
        print(f"{idioma}  @1={'✅' if en1 else '❌'}  @3={'✅' if en3 else '❌'}  {pregunta}  →  {rutas}")
    return {k: tuple(v) for k, v in resultados.items()}


if __name__ == "__main__":
    for idioma, (a1, a3, total) in evaluar("--hibrido" in sys.argv).items():
        print(f"{idioma}: acierto@1 = {a1}/{total}  ·  acierto@3 = {a3}/{total}")
