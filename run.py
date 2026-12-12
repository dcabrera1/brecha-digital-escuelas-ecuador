"""Punto de entrada único del proyecto final (equivalente al run.sh de PR7). Python solo ordena: la lógica está en sql/.

  python run.py --completa      Landing -> bronce -> plata -> oro desde cero; controles; publica si todo está en verde
  python run.py --incremental   solo el año o ciclo nuevo (D2: 2025-2026 del mismo histórico); repetirlo debe dar 0 filas tocadas
  python run.py --ca10          carga completa vs hasta 2024-25 + incremento 2025-26 (carpetas data/ca10/) y los controles 00-15
  python run.py --negativos     los controles de sql/controles/negativos/ deben FALLAR (ok = false) con su lote malo
"""
from __future__ import annotations

import argparse
import sys

from pipeline.config import utf8


def main() -> int:
    utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--completa", action="store_true")
    g.add_argument("--incremental", action="store_true")
    g.add_argument("--ca10", action="store_true")
    g.add_argument("--negativos", action="store_true")
    a = ap.parse_args()
    from pipeline import corrida  # import tardío: --help no debe cargar DuckDB
    if a.negativos:
        from pipeline import controles
        from pipeline.config import conectar
        return 0 if controles.negativos(conectar()) else 1
    if a.ca10:
        return corrida.correr_ca10()
    return corrida.correr_principal("completa" if a.completa else "incremental")


if __name__ == "__main__":
    sys.exit(main())
