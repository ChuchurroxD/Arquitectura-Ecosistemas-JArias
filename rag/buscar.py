"""Búsqueda semántica en el índice del proyecto.

Uso: poetry run python rag/buscar.py "dónde se valida el stock"
     poetry run python rag/buscar.py --tipo=python "dónde se valida el stock"   (ejercicio 5.2)
     poetry run python rag/buscar.py --hibrido "dónde se valida el stock"       (ejercicio 5.4)
"""
import re
import sys
from pathlib import Path

import chromadb

RAIZ = Path(__file__).resolve().parent.parent
TIPOS = {"python", "markdown", "sql"}
MIN_LETRAS = 4  # palabras de la consulta que se buscan literalmente en la búsqueda híbrida
POZO_SEMANTICO = 10  # candidatos semánticos que se cruzan con los exactos


def _coleccion():
    cliente = chromadb.PersistentClient(path=str(RAIZ / ".chroma"))
    try:
        return cliente.get_collection("codigo")
    except Exception as e:  # la colección no existe todavía
        raise RuntimeError("No hay índice. Ejecuta: poetry run python rag/indexar.py") from e


def buscar(consulta: str, n: int = 3, tipo: str | None = None) -> list[dict]:
    """Búsqueda por significado. tipo = python, markdown o sql limita la búsqueda (ejercicio 5.2)."""
    if tipo is not None and tipo not in TIPOS:
        raise ValueError(f"tipo debe ser uno de {sorted(TIPOS)}")
    filtro = {"where": {"tipo": tipo}} if tipo else {}
    r = _coleccion().query(query_texts=[consulta], n_results=n, **filtro)
    return [
        {**meta, "distancia": round(dist, 3), "fragmento": doc}
        for meta, dist, doc in zip(r["metadatas"][0], r["distances"][0], r["documents"][0])
    ]


def _palabras(consulta: str) -> list[str]:
    return sorted({p.lower() for p in re.findall(r"\w+", consulta) if len(p) >= MIN_LETRAS})


def _clave(hit: dict) -> str:
    return f"{hit['ruta']}:{hit['inicio']}"  # el mismo id que usa indexar.py


def combinar(semanticos: list[dict], exactos: list[dict], n: int) -> list[dict]:
    """Une por id y ordena: en ambos → solo semántico → solo exacto (ejercicio 5.4)."""
    claves_exactas = {_clave(h) for h in exactos}
    claves_semanticas = {_clave(h) for h in semanticos}
    ambos = [{**h, "origen": "ambos"} for h in semanticos if _clave(h) in claves_exactas]
    solo_sem = [{**h, "origen": "semántico"} for h in semanticos if _clave(h) not in claves_exactas]
    solo_exa = [{**h, "origen": "exacto"} for h in exactos if _clave(h) not in claves_semanticas]
    return (ambos + solo_sem + solo_exa)[:n]


def buscar_hibrido(consulta: str, n: int = 3) -> list[dict]:
    """Combina la búsqueda semántica con los fragmentos que contienen literalmente
    alguna palabra de la consulta de 4 o más letras."""
    col = _coleccion()
    semanticos = buscar(consulta, n=POZO_SEMANTICO)
    coincidencias: dict[str, dict] = {}
    for palabra in _palabras(consulta):
        r = col.get(where_document={"$contains": palabra}, include=["metadatas", "documents"])
        for meta, doc in zip(r["metadatas"], r["documents"]):
            hit = coincidencias.setdefault(_clave(meta), {**meta, "distancia": None,
                                                          "fragmento": doc, "palabras": 0})
            hit["palabras"] += 1
    exactos = sorted(coincidencias.values(), key=lambda h: -h["palabras"])
    return combinar(semanticos, exactos, n)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit('Uso: poetry run python rag/buscar.py [--tipo=python|markdown|sql] [--hibrido] "tu pregunta"')
    tipo = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--tipo=")), None)
    consulta = " ".join(args)
    hits = buscar_hibrido(consulta) if "--hibrido" in sys.argv else buscar(consulta, tipo=tipo)
    for h in hits:
        distancia = "  -  " if h["distancia"] is None else f"{h['distancia']:.3f}"
        origen = f"  [{h['origen']}]" if "origen" in h else ""
        print(f"{distancia}  {h['ruta']}:{h['inicio']}-{h['fin']}  ({h['nombre']}){origen}")
