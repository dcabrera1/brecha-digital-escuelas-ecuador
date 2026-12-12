"""Copia a data/landing/ solo los archivos útiles, según fuentes/seleccion.csv.

Landing es inmutable: si un archivo ya está con la misma huella SHA-256, se omite; si está con
otra huella, el script se detiene (no se sobrescribe un dato publicado; se agrega con otro nombre).
La copia es atómica (archivo .parcial y luego renombrado). Al final escribe
docs/fuentes/landing.csv con fuente, rol, ruta, tamaño y huella de cada archivo.

Orígenes:
  raw     data/raw/ (lo que baja scripts/descargar_fuentes.py)
  manual  carpeta con lo descargado a mano desde la red de Ecuador (por defecto ../datos)

Uso:  python scripts/seleccionar_fuentes.py [--manual RUTA] [--verificar]
      --verificar solo comprueba las huellas de lo que ya está en Landing.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SELECCION = RAIZ / "fuentes" / "seleccion.csv"
RAW = RAIZ / "data" / "raw"
LANDING = RAIZ / "data" / "landing"
MANIFIESTO = RAIZ / "docs" / "fuentes" / "landing.csv"
COLUMNAS = ["fuente", "rol", "archivo", "origen", "archivo_origen", "bytes", "sha256"]


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def resolver(fila: dict, manual: Path) -> list[tuple[Path, Path]]:
    """Devuelve pares (origen, destino). Un destino que termina en / conserva el nombre."""
    base = RAW if fila["origen"] == "raw" else manual
    patron = fila["archivo_origen"]
    origenes = sorted(base.glob(patron)) if any(c in patron for c in "*?[") else [base / patron]
    pares = []
    for o in origenes:
        destino = LANDING / fila["destino"]
        if fila["destino"].endswith("/"):
            destino = destino / o.name
        pares.append((o, destino))
    return pares


def copiar(origen: Path, destino: Path, sha_origen: str) -> str:
    if destino.exists():
        if huella(destino) == sha_origen:
            return "sin cambios"
        raise SystemExit(f"ERROR: {destino.relative_to(RAIZ)} ya existe con otra huella. "
                         "Landing es inmutable: agregue el archivo nuevo con otro nombre.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    shutil.copyfile(origen, parcial)
    if huella(parcial) != sha_origen:
        parcial.unlink()
        raise SystemExit(f"ERROR: la copia de {origen.name} no coincide con el original.")
    parcial.replace(destino)
    return "copiado"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manual", type=Path, default=RAIZ.parent / "datos")
    ap.add_argument("--verificar", action="store_true")
    args = ap.parse_args()

    if args.verificar:
        with MANIFIESTO.open(encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        malos = [r["archivo"] for r in filas
                 if not (LANDING / r["archivo"]).exists() or huella(LANDING / r["archivo"]) != r["sha256"]]
        print(f"Landing: {len(filas) - len(malos)}/{len(filas)} archivos con la huella del manifiesto.")
        for m in malos:
            print("  NO COINCIDE o FALTA:", m)
        return 1 if malos else 0

    with SELECCION.open(encoding="utf-8") as f:
        seleccion = list(csv.DictReader(f))

    salida, faltan, cuenta = [], [], {"copiado": 0, "sin cambios": 0}
    for fila in seleccion:
        pares = resolver(fila, args.manual)
        if not pares or not all(o.exists() for o, _ in pares):
            faltan.append(f"{fila['origen']}: {fila['archivo_origen']}")
            continue
        for origen, destino in pares:
            sha = huella(origen)
            cuenta[copiar(origen, destino, sha)] += 1
            salida.append({"fuente": fila["fuente"], "rol": fila["rol"],
                           "archivo": destino.relative_to(LANDING).as_posix(), "origen": fila["origen"],
                           "archivo_origen": origen.name, "bytes": origen.stat().st_size, "sha256": sha})

    if faltan:
        print("ERROR: faltan archivos de origen; no se escribe el manifiesto:", *faltan, sep="\n  ")
        return 1
    MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    with MANIFIESTO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(salida, key=lambda r: r["archivo"]))
    total = sum(int(r["bytes"]) for r in salida)
    print(f"Landing: {len(salida)} archivos ({total / 1e6:,.0f} MB): copiados {cuenta['copiado']}, "
          f"sin cambios {cuenta['sin cambios']}. Manifiesto: {MANIFIESTO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
