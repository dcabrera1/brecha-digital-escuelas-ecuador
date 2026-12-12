"""Descarga las fuentes del proyecto «brecha digital y educación» a data/raw/.

Solo biblioteca estándar. Idempotente: si un archivo ya existe con el mismo tamaño que anuncia
el servidor, no se vuelve a bajar. Al final escribe docs/fuentes/manifiesto.csv con URL, ruta,
tamaño, SHA-256 y fecha de descarga de cada archivo (evidencia para la ficha de la fuente).

Uso:  python scripts/descargar_fuentes.py [--solo enemdu,tic,poblacion,dpa,censo2010,api]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
MANIFIESTO = RAIZ / "docs" / "fuentes" / "manifiesto.csv"
AGENTE = "Mozilla/5.0 (compatible; curso-arquitectura-datos)"
PAUSA_S = 1.0  # cortesía con los servidores públicos

INEC = "https://www.ecuadorencifras.gob.ec/documentos/web-inec"
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def fuentes_enemdu() -> list[tuple[str, str, str]]:
    """ENEMDU mensual (datos abiertos, CSV) 2023-01 a 2026-05 + SPSS de un mes para etiquetas."""
    salida = []
    periodos = [(a, m) for a in (2023, 2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 6)]
    for a, m in periodos:
        url = f"{INEC}/EMPLEO/{a}/{MESES[m-1]}_{a}/2_BDD_DATOS_ABIERTOS_ENEMDU_{a}_{m:02d}_CSV.zip"
        salida.append(("enemdu", url, f"enemdu/mensual/enemdu_{a}_{m:02d}_csv.zip"))
    salida.append(("enemdu", f"{INEC}/EMPLEO/2026/Mayo_2026/1_BDD_ENEMDU_2026_05_SPSS.zip",
                   "enemdu/etiquetas/enemdu_2026_05_spss.zip"))
    return salida


def fuentes_tic() -> list[tuple[str, str, str]]:
    """ENEMDU-TIC (julio de cada año): CSV de datos abiertos 2022–2025 + SPSS 2025 (etiquetas)."""
    salida = [("tic", f"{INEC}/Estadisticas_Sociales/TIC/{a}/2_BDD_DATOS_ABIERTOS_ENEMDU_TICS_{a}_07_CSV.zip",
               f"tic/tic_{a}_07_csv.zip") for a in (2022, 2023, 2024, 2025)]
    salida.append(("tic", f"{INEC}/Estadisticas_Sociales/TIC/2025/1_BDD_ENEMDU_TICS_2025_07_SPSS.zip",
                   "tic/etiquetas/tic_2025_07_spss.zip"))
    return salida


def fuentes_poblacion() -> list[tuple[str, str, str]]:
    return [("poblacion", f"{INEC}/Poblacion_y_Demografia/Proyecciones_Poblacionales/censo_2022/"
             "revision_2024_areas/Tabulados_Estimacion_Proyeccion_v2.xlsx", "poblacion/proyecciones_revision_2024.xlsx")]


def fuentes_dpa() -> list[tuple[str, str, str]]:
    return [("dpa", f"{INEC}/Cartografia/Clasificador_Geografico/CLASIFICADOR_GEOGRAFICO_{a}.zip",
             f"dpa/clasificador_{a}.zip") for a in (2024, 2025, 2026)]


# Tabulados del Censo 2010 (INEC, página «Información censal cantonal»): id → nombre del archivo
CENSO_2010 = {
    318: "uso_internet_5mas_parroquia", 325: "nivel_instruccion_parroquia_area",
    330: "nivel_instruccion_canton", 336: "asistencia_clases_provincia_edad",
    324: "poblacion_grupos_edad_parroquia_area", 1345: "viviendas_hogares_area_canton",
    342: "telefono_convencional_parroquia", 313: "alfabetismo_parroquia_area", 334: "codigos_dpa_2010",
}


def fuentes_censo2010() -> list[tuple[str, str, str]]:
    base = "https://www.ecuadorencifras.gob.ec/wp-content/plugins/download-monitor/download.php"
    return [("censo2010", f"{base}?id={i}&force=1", f"censo2010/{i}_{n}.xls") for i, n in CENSO_2010.items()]


BM_INDICADORES = ["IT.NET.USER.ZS", "IT.NET.BBND.P2", "SE.SEC.ENRR", "SE.XPD.TOTL.GD.ZS",
                  "SE.SEC.CMPT.LO.ZS", "NY.GDP.PCAP.CD", "SP.POP.0014.TO.ZS"]
UIS_INDICADORES = ["CR.1", "CR.2", "CR.3", "CR.1.URB", "CR.1.RUR", "CR.2.URB", "CR.2.RUR", "CR.3.URB", "CR.3.RUR"]
PAISES = ["ECU", "COL", "PER", "CHL", "BOL"]


def fuentes_api() -> list[tuple[str, str, str]]:
    salida = [("banco_mundial", f"https://api.worldbank.org/v2/country/{';'.join(PAISES)};LCN/indicator/{i}"
               f"?format=json&date=2010:2025&per_page=1000", f"api/banco_mundial/{i}.json") for i in BM_INDICADORES]
    salida += [("unesco_uis", f"https://api.uis.unesco.org/api/public/data/indicators?indicator={i}&geoUnit={p}",
                f"api/unesco_uis/{i}_{p}.json") for i in UIS_INDICADORES for p in PAISES]
    return salida


GRUPOS = {"enemdu": fuentes_enemdu, "tic": fuentes_tic, "poblacion": fuentes_poblacion,
          "dpa": fuentes_dpa, "censo2010": fuentes_censo2010, "api": fuentes_api}


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar(url: str, destino: Path, intentos: int = 3) -> str:
    """Descarga a un temporal y renombra al final (escritura atómica). Devuelve el estado."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    for intento in range(1, intentos + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=300) as r:
                esperado = r.headers.get("Content-Length")
                if destino.exists() and esperado and int(esperado) == destino.stat().st_size:
                    return "ya existía"
                tmp = destino.with_suffix(destino.suffix + ".parcial")
                with tmp.open("wb") as out:
                    for bloque in iter(lambda: r.read(1 << 20), b""):
                        out.write(bloque)
            if destino.suffix == ".json":  # una API que responde HTML o error no es un dato válido
                json.loads(tmp.read_text(encoding="utf-8"))
            tmp.replace(destino)
            return "descargado"
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            if intento == intentos:
                return f"ERROR: {type(e).__name__}: {str(e)[:120]}"
            time.sleep(2 ** intento)  # reintento con espera creciente
    return "ERROR"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--solo", default=",".join(GRUPOS), help="grupos separados por coma: " + ",".join(GRUPOS))
    args = p.parse_args()
    filas, errores = [], 0
    for grupo in args.solo.split(","):
        for fuente, url, rel in GRUPOS[grupo]():
            destino = RAW / rel
            estado = descargar(url, destino)
            ok = not estado.startswith("ERROR")
            errores += not ok
            filas.append({"fuente": fuente, "archivo": rel, "url": url, "estado": estado,
                          "bytes": destino.stat().st_size if ok else "",
                          "sha256": sha256(destino) if ok else "",
                          "descargado_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
            print(f"{estado:12} {rel}")
            time.sleep(PAUSA_S)
    MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    previas = {}
    if MANIFIESTO.exists():
        with MANIFIESTO.open(encoding="utf-8", newline="") as f:
            previas = {r["archivo"]: r for r in csv.DictReader(f)}
    previas.update({r["archivo"]: r for r in filas})
    with MANIFIESTO.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(sorted(previas.values(), key=lambda r: r["archivo"]))
    print(f"\n{len(filas)} archivos procesados, {errores} con error. Manifiesto: {MANIFIESTO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
