"""Construye la versión Word (.docx) del informe desde docs/pdf/informe.md, la misma fuente que el PDF.

Uso: python scripts/construir_docx.py [--salida docs/pdf/cabrera_david_proyecto_final.docx]
Requiere: python-docx. Entiende el Markdown que usa el informe: títulos #/##, párrafos con
**negrita**, *cursiva* y `código`, listas (- y 1.), tablas con | y mosaicos de capturas
(tablas con encabezado vacío cuyas celdas traen ![](imagen)<br>*Demuestra: …*).
El Word sirve para editar; Word puede paginar distinto del PDF, así que conviene revisar el largo al abrirlo.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.image.image import Image as ImagenDocx

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "docs" / "pdf" / "informe.md"
AZUL = RGBColor(0x0B, 0x48, 0x84)
ANCHO_UTIL_CM = 18.0  # A4 (21 cm) menos 1,5 cm por lado

INLINE = re.compile(r"(\[[^\]]+\]\([^)]+\)|\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")


def agregar_texto(par, texto: str, tam: float | None = None, cursiva_base: bool = False) -> None:
    """Escribe texto con **negrita**, *cursiva* y `código` en un párrafo."""
    for trozo in INLINE.split(texto):
        if not trozo:
            continue
        enlace = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", trozo)
        if enlace:
            hipervinculo(par, enlace.group(1), enlace.group(2), tam)
            continue
        if trozo.startswith("**") and trozo.endswith("**"):
            # la negrita puede traer `código` dentro
            for sub in re.split(r"(`[^`]+`)", trozo[2:-2]):
                if sub:
                    r = _run(par, sub.strip("`") if sub.startswith("`") else sub, tam, codigo=sub.startswith("`"))
                    r.bold = True
                    r.italic = cursiva_base or None
        elif trozo.startswith("`") and trozo.endswith("`"):
            r = _run(par, trozo[1:-1], tam, codigo=True)
            r.italic = cursiva_base or None
        elif trozo.startswith("*") and trozo.endswith("*") and len(trozo) > 2:
            r = _run(par, trozo[1:-1], tam)
            r.italic = True
        else:
            r = _run(par, trozo, tam)
            r.italic = cursiva_base or None


def hipervinculo(par, texto: str, url: str, tam: float | None = None) -> None:
    """Agrega un enlace que se puede pulsar en Word (azul y subrayado)."""
    rid = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1D4FB8")
    sub = OxmlElement("w:u")
    sub.set(qn("w:val"), "single")
    rpr.append(color)
    if tam:
        for etq in ("w:sz", "w:szCs"):
            sz = OxmlElement(etq)
            sz.set(qn("w:val"), str(int(tam * 2)))
            rpr.append(sz)
    rpr.append(sub)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = texto
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    h.append(r)
    par._p.append(h)


def _run(par, texto, tam, codigo=False):
    r = par.add_run(texto)
    if codigo:
        r.font.name = "Consolas"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        r.font.size = Pt((tam or 10) - 1)
        sombra = OxmlElement("w:shd")
        sombra.set(qn("w:val"), "clear")
        sombra.set(qn("w:color"), "auto")
        sombra.set(qn("w:fill"), "F1F3F6")
        r._element.rPr.append(sombra)
    elif tam:
        r.font.size = Pt(tam)
    return r


def espaciado(par, antes=0, despues=3, interlineado=1.1):
    f = par.paragraph_format
    f.space_before, f.space_after, f.line_spacing = Pt(antes), Pt(despues), interlineado


def borde_celdas(tabla, color="C9D1DC"):
    bordes = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = OxmlElement(f"w:{lado}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "4")
        b.set(qn("w:color"), color)
        bordes.append(b)
    tblPr = tabla._tbl.tblPr
    despues = [c for c in tblPr if c.tag in (qn("w:shd"), qn("w:tblLayout"), qn("w:tblCellMar"), qn("w:tblLook"))]
    if despues:  # el esquema exige tblBorders antes de estos
        despues[0].addprevious(bordes)
    else:
        tblPr.append(bordes)


def sombrear(celda, color):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    celda._tc.get_or_add_tcPr().append(shd)


def fila_sin_cortes(fila):
    trPr = fila._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def encabezado_repetido(fila):
    trPr = fila._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def imagen(par, ruta: Path, ancho_max_cm: float, alto_max_cm: float):
    im = ImagenDocx.from_file(str(ruta))
    w, h = im.px_width, im.px_height
    ancho = min(ancho_max_cm, alto_max_cm * w / h)
    par.add_run().add_picture(str(ruta), width=Cm(ancho))


def celdas(linea: str) -> list[str]:
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def tabla_md(doc, filas: list[str]):
    cab = celdas(filas[0])
    cuerpo = [celdas(f) for f in filas[2:]]
    mosaico = all(not c for c in cab)
    ncol = len(cab)
    t = doc.add_table(rows=0, cols=ncol)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    borde_celdas(t, "DDE3EA" if mosaico else "C9D1DC")

    # anchos: proporcionales al texto más largo de cada columna (con mínimo), o iguales en mosaicos
    if mosaico:
        anchos = [ANCHO_UTIL_CM / ncol] * ncol
    else:
        largos = [max(len(re.sub(r"[`*]", "", f[i])) if i < len(f) else 0 for f in [cab] + cuerpo) for i in range(ncol)]
        largos = [max(8, min(l, 90)) for l in largos]
        anchos = [ANCHO_UTIL_CM * l / sum(largos) for l in largos]

    def poner(fila_celdas, valores, es_cab=False):
        for i, celda in enumerate(fila_celdas):
            celda.width = Cm(anchos[i])
            valor = valores[i] if i < len(valores) else ""
            par = celda.paragraphs[0]
            espaciado(par, 1, 1, 1.0)
            if mosaico:
                m = re.match(r"!\[[^\]]*\]\(([^)]+)\)(?:<br>)?(.*)", valor)
                if m:
                    imagen(par, FUENTE.parent / m.group(1), anchos[i] - 0.4, 6.2)
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    pie = celda.add_paragraph()
                    espaciado(pie, 2, 2, 1.0)
                    agregar_texto(pie, m.group(2).strip().strip("*"), 8.5, cursiva_base=True)
                continue
            for k, trozo in enumerate(valor.split("<br>")):
                p = par if k == 0 else celda.add_paragraph()
                agregar_texto(p, trozo, 8.5)
                if es_cab:
                    for r in p.runs:
                        r.bold = True
            if es_cab:
                sombrear(celda, "E8F0FA")

    if not mosaico:
        f = t.add_row()
        poner(f.cells, cab, es_cab=True)
        fila_sin_cortes(f)
        encabezado_repetido(f)
    for valores in cuerpo:
        f = t.add_row()
        poner(f.cells, valores)
        fila_sin_cortes(f)
    # espacio después de la tabla
    espaciado(doc.add_paragraph(), 0, 2, 1.0)


def estilos(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.font.size = Pt(10)
    idioma = OxmlElement("w:lang")
    idioma.set(qn("w:val"), "es-EC")
    normal.element.rPr.append(idioma)
    for nombre, tam, antes in (("Heading 1", 15, 10), ("Heading 2", 12, 8)):
        e = doc.styles[nombre]
        e.font.name, e.font.size, e.font.bold, e.font.color.rgb = "Calibri", Pt(tam), True, AZUL
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):  # que no la pise el tema
            e.element.rPr.rFonts.attrib.pop(qn(attr), None)
        e.paragraph_format.space_before, e.paragraph_format.space_after = Pt(antes), Pt(3)
        e.paragraph_format.keep_with_next = True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "docs" / "pdf" / "cabrera_david_proyecto_final.docx"))
    args = ap.parse_args()

    texto = re.sub(r"<!--.*?-->", "", FUENTE.read_text(encoding="utf-8"), flags=re.S)
    lineas = texto.split("\n")

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.5)
    sec.top_margin = sec.bottom_margin = Cm(1.6)
    estilos(doc)
    doc.core_properties.author = "David de Jesús Cabrera"
    doc.core_properties.title = "Brecha digital y aprendizaje en las escuelas del Ecuador"
    doc.core_properties.language = "es-EC"

    i = 0
    while i < len(lineas):
        l = lineas[i]
        s = l.strip()
        if not s or s == "---":
            i += 1
            continue
        if s.startswith("# ") or s.startswith("## "):
            nivel = 1 if s.startswith("# ") else 2
            h = doc.add_heading(level=nivel)
            agregar_texto(h, s.lstrip("#").strip())
            if s.startswith("# Anexo"):
                h.paragraph_format.page_break_before = True
            i += 1
            continue
        if s.startswith("|"):
            bloque = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                bloque.append(lineas[i])
                i += 1
            tabla_md(doc, bloque)
            continue
        m = re.match(r"!\[[^\]]*\]\(([^)]+)\)", s)
        if m:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            espaciado(p, 3, 1)
            p.paragraph_format.keep_with_next = True
            imagen(p, FUENTE.parent / m.group(1), 16.5, 11.5)
            i += 1
            continue
        m = re.match(r"(- |(\d+)\. )(.*)", s)
        if m:
            if m.group(2):
                p = doc.add_paragraph(style="List Number")
                p.style = doc.styles["Normal"]
                p.paragraph_format.left_indent = Cm(0.6)
                p.paragraph_format.first_line_indent = Cm(-0.5)
                p.add_run(f"{m.group(2)}.\t")
                p.paragraph_format.tab_stops.add_tab_stop(Cm(0.6))
            else:
                p = doc.add_paragraph(style="List Bullet")
            espaciado(p, 0, 1.5)
            agregar_texto(p, m.group(3))
            i += 1
            continue
        p = doc.add_paragraph()
        espaciado(p, 2, 3)
        if s.startswith("*Demuestra"):
            agregar_texto(p, s.strip("*"), 9, cursiva_base=True)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            agregar_texto(p, s)
        i += 1

    zoom = doc.settings.element.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None:  # la plantilla de python-docx lo omite
        zoom.set(qn("w:percent"), "100")
    doc.save(args.salida)
    print(f"Word: {args.salida}")


if __name__ == "__main__":
    main()
