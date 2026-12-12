"""Punto de entrada único del proyecto final (equivalente al run.sh de PR7). Python solo ordena: la lógica está en sql/.

  python run.py --completa      Landing -> bronce -> plata -> oro desde cero; controles; publica si todo está en verde
  python run.py --completa --hasta 2024   carga inicial parcial (AMIE hasta 2024-25): oro v0; el --incremental siguiente deja oro v1
  python run.py --incremental   solo el año o ciclo nuevo (D2: 2025-2026 del mismo histórico); repetirlo debe dar 0 filas tocadas
  python run.py --ca10          carga completa vs hasta 2024-25 + incremento 2025-26 (carpetas data/ca10/) y los controles 00-15
  python run.py --negativos     los controles REALES (02, 05, 14) contra un lote envenenado deben FALLAR; limpios, pasar
  python run.py --atomicidad    corrida --incremental con fallo inyectado: salida != 0, <tipo>_rojo, lo publicado idéntico, sin carpeta temporal
  python run.py --viaje         oro v0 frente a oro v1 (viaje en el tiempo de Delta)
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
    g.add_argument("--atomicidad", action="store_true")
    g.add_argument("--viaje", action="store_true")
    ap.add_argument("--hasta", type=int, help="con --completa: último año lectivo de AMIE a cargar (p. ej. 2024)")
    a = ap.parse_args()
    from pipeline import corrida  # import tardío: --help no debe cargar DuckDB
    if a.negativos:
        from pipeline import controles, pruebas
        from pipeline.config import conectar
        ok1 = controles.negativos(conectar())        # predicados sobre un lote en memoria (sql/controles/negativos/)
        ok2 = pruebas.negativos_reales()             # los controles reales contra datos envenenados
        return 0 if ok1 and ok2 else 1
    if a.atomicidad:
        from pipeline import pruebas
        return 0 if pruebas.atomicidad() else 1
    if a.viaje:
        from pipeline import pruebas
        pruebas.viaje_en_el_tiempo()
        return 0
    if a.hasta is not None and not a.completa:
        ap.error("--hasta solo se combina con --completa")
    if a.ca10:
        return corrida.correr_ca10()
    return corrida.correr_principal("completa" if a.completa else "incremental", hasta=a.hasta)


if __name__ == "__main__":
    sys.exit(main())
