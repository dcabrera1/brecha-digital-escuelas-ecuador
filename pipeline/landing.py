"""Landing -> Bronce: conversión a Parquet, todo texto, solo con las columnas permitidas.

Reglas (ADR-001): se convierte una sola vez por SHA-256 del archivo de Landing; bronce solo agrega
(un año ya convertido no se reescribe; si su contenido cambió entre cortes, la corrida se detiene: S1);
este módulo es el único que lee fuera de las capas y solo lee de data/landing/.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path

import duckdb
import openpyxl
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

from .config import BRONCE, CONTROL, DATA, LANDING, RAIZ, TMP_CONV, ErrorDeContrato, rel

# Columnas permitidas en bronce (ficha de modelado: 10 de AMIE; Censo 3; INEVAL sin sexo, nacimiento ni etnia)
AMIE_COLS = ["Año_lectivo", "Cod_Provincia", "Cod_Canton", "Cod_Parroquia", "Nombre_Institucion",
             "Codigo_Institucion", "Sostenimiento", "Area", "Total_Estudiantes", "Aceso_a_Internet"]
INEVAL_COLS = ["ciclo", "codigo", "amie", "grado", "estado_eval", "inev", "fex_inev"]
CENSO_COLS = ["CANTON", "P03", "P2102"]
DPA_COLS = ["dpa_provin", "dpa_despro", "dpa_canton", "dpa_descan"]

AMIE_XLSX = LANDING / "amie" / "registro_historico_2009_2026_inicio.xlsx"
CENSO_ZIP = LANDING / "censo2022" / "bdd_cpv2022_manloc_csv.zip"
TABULADO_ZIP = LANDING / "censo2022" / "tabulados_tic_cpv2022_csv.zip"
TABULADO_UTF8 = CONTROL / "tabulado_tic_1_1_utf8.csv"


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 22), b""):
            h.update(bloque)
    return h.hexdigest()


def _convertido(con: duckdb.DuckDBPyConnection, sha: str) -> bool:
    """La huella ya se convirtió Y su destino sigue en disco. Si bronce (o el tabulado) se borró, se reconvierte:
    la bitácora sola no basta (caso real del 2026-12-16: bitácora conservada y bronce borrado -> «bronce de AMIE vacío»)."""
    destinos = [r[0] for r in con.execute("SELECT DISTINCT destino FROM bitacora.cargas WHERE sha256 = ?", [sha]).fetchall()]
    if not destinos:
        return False
    for d in destinos:
        ruta = (RAIZ / d) if d.startswith("data/") else (DATA / d)
        if d in COMPARTIDAS:      # carpeta que comparten varias fuentes: no prueba nada sobre ESTE archivo (registro antiguo)
            return False
        if not ruta.exists() or (ruta.is_dir() and not any(ruta.iterdir())):
            return False
    return True


COMPARTIDAS = {"bronce/ineval", "bronce/dpa"}   # destinos de varios zip: se registra el archivo exacto, no la carpeta


def _registrar(con, sha, fuente, archivo: Path, destino: str, filas: int, segundos: float) -> None:
    con.execute("DELETE FROM bitacora.cargas WHERE sha256 = ?", [sha])   # una fila por huella: la última conversión manda
    con.execute("INSERT INTO bitacora.cargas VALUES (?,?,?,?,?,?,?)",
                [sha, fuente, rel(archivo), destino, filas, segundos, datetime.now()])


def _huella_archivo(con, ruta: Path) -> tuple[int, int]:
    r = con.execute(f"SELECT count(*), coalesce(sum(hash(t)), 0) FROM read_parquet('{rel(ruta)}') AS t").fetchall()[0]
    return int(r[0]), int(r[1])


def _publicar_bronce(con, tmp: Path, final: Path) -> bool:
    """Mueve un Parquet convertido a bronce. Devuelve True si se agregó, False si ya estaba igual.
    Bronce solo agrega: si el archivo existe con otro contenido, se detiene (hay que decidir una recarga completa)."""
    final.parent.mkdir(parents=True, exist_ok=True)
    if final.exists():
        if _huella_archivo(con, final) == _huella_archivo(con, tmp):
            tmp.unlink()
            return False
        tmp.unlink()
        raise ErrorDeContrato(f"{rel(final)} ya está en bronce con otro contenido (el corte de la fuente cambió un año ya "
                              "cargado, supuesto S1 del ADR-001): bronce solo agrega; revise y recargue desde cero.")
    os.replace(tmp, final)
    return True


def _texto(v) -> str | None:
    """Celda -> texto crudo: un número entero guardado como 12.0 se escribe 12 (no se altera ningún otro valor)."""
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


# ---------------------------------------------------------------- AMIE (xlsx de 146 MB, lectura en lotes)
def convertir_amie(con, ruta: Path = AMIE_XLSX) -> dict | None:
    """xlsx -> un Parquet por año lectivo (data/bronce/amie_historico/amie_<año>.parquet). Devuelve métricas o None."""
    sha = sha256(ruta)
    if _convertido(con, sha):
        return None
    t0 = time.time()
    TMP_CONV.mkdir(parents=True, exist_ok=True)
    tmp_dir = TMP_CONV / "amie"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True)
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    schema = pa.schema([(c, pa.string()) for c in AMIE_COLS])
    escritores: dict[str, pq.ParquetWriter] = {}
    buffer: dict[str, list[list]] = {}
    idx: list[int] | None = None
    leidas = filas = 0

    def volcar(anio: str) -> None:
        lote = buffer.pop(anio, [])
        if not lote:
            return
        if anio not in escritores:
            escritores[anio] = pq.ParquetWriter(tmp_dir / f"amie_{anio}.parquet", schema, compression="zstd")
        columnas = list(zip(*lote))
        escritores[anio].write_table(pa.table({c: pa.array(columnas[i], type=pa.string()) for i, c in enumerate(AMIE_COLS)}))

    try:
        for fila in ws.iter_rows(values_only=True):
            leidas += 1
            if idx is None:  # encabezado: la primera fila que trae «lectivo»
                if fila and any(isinstance(x, str) and "lectivo" in x.lower() for x in fila if x):
                    nombres = [str(x).strip() if x is not None else "" for x in fila]
                    faltan = [c for c in AMIE_COLS if c not in nombres]
                    if faltan:
                        raise ErrorDeContrato(f"AMIE: faltan columnas {faltan} en el encabezado del xlsx")
                    idx = [nombres.index(c) for c in AMIE_COLS]
                continue
            valores = [_texto(fila[i]) if i < len(fila) else None for i in idx]
            if all(v is None for v in valores):  # fila vacía (solo formato)
                continue
            if valores[0] is None:
                raise ErrorDeContrato("AMIE: fila con datos y sin Año_lectivo")
            anio = valores[0].strip()[:4]
            buffer.setdefault(anio, []).append(valores)
            filas += 1
            if len(buffer[anio]) >= 20000:
                volcar(anio)
        for anio in list(buffer):
            volcar(anio)
    finally:
        wb.close()
        for w in escritores.values():
            w.close()
    if idx is None or filas == 0:
        raise ErrorDeContrato("AMIE: el xlsx no trajo encabezado o filas con datos")

    # Huella por año de este corte frente al corte anterior (S1): si un año ya cargado cambió, se detiene
    nuevos = 0
    for tmp in sorted(tmp_dir.glob("amie_*.parquet")):
        anio = int(tmp.stem.split("_")[1])
        h = _huella_archivo(con, tmp)
        final = BRONCE / "amie_historico" / tmp.name
        if _publicar_bronce(con, tmp, final):
            nuevos += 1
        con.execute("INSERT INTO bitacora.huella_anio_amie SELECT ?, ?, ?, ? WHERE NOT EXISTS "
                    "(SELECT 1 FROM bitacora.huella_anio_amie WHERE anio_lectivo_id = ? AND filas = ? AND huella = ?)",
                    [sha, anio, h[0], h[1], anio, h[0], h[1]])
    shutil.rmtree(tmp_dir, ignore_errors=True)
    seg = time.time() - t0
    _registrar(con, sha, "amie", ruta, "bronce/amie_historico", filas, seg)
    return {"tabla": "xlsx_amie", "filas": filas, "leidas": leidas, "anios_nuevos": nuevos, "segundos": seg}


# ---------------------------------------------------------------- INEVAL (3 zips; el separador cambia por ciclo)
def convertir_ineval(con) -> list[dict]:
    salida = []
    for z in sorted((LANDING / "ineval").glob("*.zip")):
        sha = sha256(z)
        if _convertido(con, sha):
            continue
        t0 = time.time()
        tmp_dir = TMP_CONV / "ineval"
        shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True)
        with zipfile.ZipFile(z) as zf:
            nombre = next(i.filename for i in zf.infolist() if i.filename.lower().endswith(".csv"))
            zf.extract(nombre, tmp_dir)
        csv = tmp_dir / nombre
        cabecera = csv.open(encoding="utf-8-sig").readline()
        sep = ";" if cabecera.count(";") > cabecera.count(",") else ","   # deriva de esquema: ; / , / ;
        cols = ", ".join(INEVAL_COLS)
        tmp = tmp_dir / "ineval.parquet"
        con.execute(f"""COPY (SELECT {cols} FROM read_csv('{rel(csv)}', delim='{sep}', header=true, all_varchar=true))
                        TO '{rel(tmp)}' (FORMAT parquet, COMPRESSION zstd)""")
        ciclos = con.execute(f"SELECT DISTINCT left(trim(ciclo), 4) FROM read_parquet('{rel(tmp)}')").fetchall()
        if len(ciclos) != 1:
            raise ErrorDeContrato(f"{z.name}: se esperaba un ciclo y hay {ciclos}")
        filas = con.execute(f"SELECT count(*) FROM read_parquet('{rel(tmp)}')").fetchall()[0][0]
        _publicar_bronce(con, tmp, BRONCE / "ineval" / f"ineval_{ciclos[0][0]}.parquet")
        shutil.rmtree(tmp_dir, ignore_errors=True)
        seg = time.time() - t0
        _registrar(con, sha, "ineval", z, f"bronce/ineval/ineval_{ciclos[0][0]}.parquet", filas, seg)
        salida.append({"tabla": z.name, "filas": filas, "segundos": seg})
    return salida


# ---------------------------------------------------------------- Censo (4,55 GB dentro del zip: se lee por flujo, 3 columnas)
def convertir_censo(con) -> dict | None:
    sha = sha256(CENSO_ZIP)
    if _convertido(con, sha):
        return None
    t0 = time.time()
    tmp_dir = TMP_CONV / "censo"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True)
    tmp = tmp_dir / "censo_poblacion.parquet"
    schema = pa.schema([(c, pa.string()) for c in CENSO_COLS])
    filas = 0
    with zipfile.ZipFile(CENSO_ZIP) as zf:
        nombre = next(i.filename for i in zf.infolist() if i.filename.endswith("Poblacion_Manloc.csv"))
        with zf.open(nombre) as f, pq.ParquetWriter(tmp, schema, compression="zstd") as w:
            lector = pacsv.open_csv(
                f, read_options=pacsv.ReadOptions(block_size=1 << 25),
                parse_options=pacsv.ParseOptions(delimiter=";", quote_char=False),
                convert_options=pacsv.ConvertOptions(include_columns=CENSO_COLS, strings_can_be_null=True,
                                                     column_types={c: pa.string() for c in CENSO_COLS}))
            for lote in lector:
                w.write_batch(lote)
                filas += lote.num_rows
    if filas == 0:
        raise ErrorDeContrato("Censo: la tabla de personas no trajo filas")
    destino = BRONCE / "censo_poblacion" / "censo_poblacion.parquet"
    _publicar_bronce(con, tmp, destino)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    seg = time.time() - t0
    _registrar(con, sha, "censo2022", CENSO_ZIP, "bronce/censo_poblacion", filas, seg)
    return {"tabla": "censo_poblacion", "filas": filas, "segundos": seg}


# ---------------------------------------------------------------- Clasificador geográfico (hoja CANTONES de cada zip)
def convertir_dpa(con) -> list[dict]:
    salida = []
    for z in sorted((LANDING / "dpa").glob("clasificador_*.zip")):
        sha = sha256(z)
        if _convertido(con, sha):
            continue
        t0 = time.time()
        anio = z.stem.split("_")[1]
        with zipfile.ZipFile(z) as zf:
            nombre = next(i.filename for i in zf.infolist() if i.filename.lower().endswith(".xlsx"))
            wb = openpyxl.load_workbook(io.BytesIO(zf.read(nombre)), read_only=True, data_only=True)
        filas = []
        encabezado = False
        for f in wb["CANTONES"].iter_rows(values_only=True):
            vals = [x for x in f if x is not None]
            if not encabezado:
                encabezado = "DPA_CANTON" in vals
                continue
            if len(vals) >= 4:
                filas.append([str(x).strip() for x in vals[:4]])
        wb.close()
        if not filas:
            raise ErrorDeContrato(f"{z.name}: la hoja CANTONES no trajo filas")
        tmp_dir = TMP_CONV / "dpa"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp = tmp_dir / f"clasificador_{anio}.parquet"
        cols = list(zip(*filas))
        pq.write_table(pa.table({c: pa.array(cols[i], type=pa.string()) for i, c in enumerate(DPA_COLS)}), tmp)
        _publicar_bronce(con, tmp, BRONCE / "dpa" / tmp.name)
        _registrar(con, sha, "dpa", z, f"bronce/dpa/{tmp.name}", len(filas), time.time() - t0)
        salida.append({"tabla": z.name, "filas": len(filas), "segundos": time.time() - t0})
    return salida


# ---------------------------------------------------------------- Tabulado 1.1 del Censo (control externo, S-R7)
def convertir_tabulado(con) -> dict | None:
    sha = sha256(TABULADO_ZIP)
    if _convertido(con, sha) and TABULADO_UTF8.exists():
        return None
    with zipfile.ZipFile(TABULADO_ZIP) as zf:
        texto = zf.read("1.1.csv").decode("cp1252", errors="replace")   # el CSV del INEC no es UTF-8 (ficha-censo, C12)
    CONTROL.mkdir(parents=True, exist_ok=True)
    tmp = TABULADO_UTF8.with_suffix(".csv.parcial")
    tmp.write_text(texto, encoding="utf-8", newline="")
    os.replace(tmp, TABULADO_UTF8)
    con.execute("DELETE FROM bitacora.cargas WHERE sha256 = ?", [sha])
    _registrar(con, sha, "censo2022_tabulado", TABULADO_ZIP, rel(TABULADO_UTF8), texto.count("\n"), 0.0)
    return {"tabla": "tabulado_tic_1_1", "filas": texto.count("\n")}


def convertir_todo(con) -> dict:
    """Convierte lo que falta (idempotente por SHA-256). Devuelve lo convertido y los segundos de cada fuente."""
    r = {"amie": convertir_amie(con), "ineval": convertir_ineval(con), "censo": convertir_censo(con),
         "dpa": convertir_dpa(con), "tabulado": convertir_tabulado(con)}
    return r
