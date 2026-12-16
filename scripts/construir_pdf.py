"""Construye el PDF de entrega desde docs/pdf/informe.md (Markdown -> HTML con estilo -> PDF con Edge/Chromium headless).

Uso: python scripts/construir_pdf.py [--salida docs/pdf/cabrera_david_proyecto_final.pdf]
Requiere: markdown y playwright (usa el Edge instalado: channel="msedge"). Las imágenes se resuelven relativas a docs/pdf/.
Imprime el número de páginas del cuerpo (antes de «Anexo») y del total, para vigilar el límite de 10 páginas.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "docs" / "pdf" / "informe.md"

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 9.6pt; line-height: 1.32; color: #1b1b1b; }
h1 { font-size: 16pt; margin: 0 0 4pt; color: #0b4884; }
h2 { font-size: 12.5pt; margin: 10pt 0 3pt; color: #0b4884; border-bottom: 1px solid #c9d7ea; padding-bottom: 1pt; }
h3 { font-size: 10.5pt; margin: 7pt 0 2pt; color: #1b3a5c; }
p, li { margin: 2pt 0; }
ul, ol { margin: 2pt 0 2pt 14pt; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 4pt 0; font-size: 8.4pt; page-break-inside: auto; }
th, td { border: 1px solid #c9d1dc; padding: 2pt 4pt; vertical-align: top; }
th { background: #e8f0fa; text-align: left; }
tr { page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 8.4pt; background: #f3f5f8; padding: 0 2px; }
img { max-width: 100%; max-height: 118mm; display: block; margin: 3pt auto; border: 1px solid #dde3ea; }
td img { max-height: 62mm; }
em { color: #333; }
blockquote { border-left: 3px solid #e3a008; background: #fff8e6; margin: 5pt 0; padding: 3pt 8pt; }
.salto { page-break-before: always; }
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "docs" / "pdf" / "cabrera_david_proyecto_final.pdf"))
    args = ap.parse_args()

    texto = FUENTE.read_text(encoding="utf-8")
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)          # comentarios de trabajo (conteo de palabras)
    cuerpo = markdown.markdown(texto, extensions=["tables", "sane_lists", "attr_list", "md_in_html"])
    html = f"<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{cuerpo}</body></html>"
    tmp = FUENTE.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge", headless=True)
        pag = nav.new_page()
        pag.goto(tmp.as_uri())
        pag.wait_for_load_state("networkidle")
        pag.pdf(path=args.salida, format="A4", print_background=True,
                margin={"top": "16mm", "bottom": "16mm", "left": "15mm", "right": "15mm"})
        nav.close()

    from pypdf import PdfReader  # solo para contar páginas
    lector = PdfReader(args.salida)
    total = len(lector.pages)
    cuerpo_pag = next((i for i, pg in enumerate(lector.pages) if "Anexo" in (pg.extract_text() or "").split("\n")[0:3].__str__()), total)
    print(f"PDF: {args.salida}\npáginas totales: {total}; cuerpo (antes del anexo): {cuerpo_pag}")


if __name__ == "__main__":
    main()
