"""Tools for document extraction, interview coding review and Chinese figures."""

import argparse
import csv
import os
from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager
import pymupdf
from docx import Document


ROOT = Path(__file__).resolve().parent
UNIT_FIELDS = ("source", "unit_type", "unit", "text")
CODE_FIELDS = (*UNIT_FIELDS, "code", "hits")


def document_units(path):
    """Yield nonempty PDF pages or DOCX body paragraphs and table rows."""
    def rows(kind, values):
        for number, value in enumerate(values, 1):
            if value.strip():
                yield dict(source=str(path), unit_type=kind, unit=number, text=value.strip())

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with pymupdf.open(path) as pdf:
            yield from rows("page", (page.get_text(sort=True) for page in pdf))
    elif suffix == ".docx":
        document = Document(path)
        yield from rows("paragraph", (paragraph.text for paragraph in document.paragraphs))
        for number, table in enumerate(document.tables, 1):
            yield from rows(f"table_{number}_row", (
                "\t".join(cell.text for cell in row.cells) for row in table.rows
            ))
    else:
        raise ValueError(f"Unsupported document format: {path}")


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def write_rows(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def candidate_codes(units, codebook):
    """Yield review candidates with source locations and contributing keywords."""
    keywords_by_code = {}
    for row in codebook:
        code, keyword = row["code"].strip(), row["keyword"].strip()
        if not code or not keyword:
            raise ValueError("Each codebook row needs a code and a keyword.")
        keywords_by_code.setdefault(code, {}).setdefault(keyword.casefold(), keyword)

    for unit in units:
        normalized_text = unit["text"].casefold()
        for code, keywords in keywords_by_code.items():
            hits = [keyword for normalized, keyword in keywords.items() if normalized in normalized_text]
            if hits:
                yield {**{field: unit[field] for field in UNIT_FIELDS}, "code": code, "hits": " | ".join(hits)}


def configure_chinese_plots(text="中文科研绘图−0123"):
    """Select a font covering text; use the font shipped in PyMuPDF if needed."""
    required = {ord(character) for character in text if not character.isspace()}
    custom_font = os.environ.get("RESEARCH_CJK_FONT")
    if custom_font:
        candidates = [Path(custom_font).expanduser()]
    else:
        families = ("Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "PingFang SC", "SimHei")
        system_fonts = [font for font in font_manager.fontManager.ttflist if font.name in families]
        system_fonts.sort(key=lambda font: (
            families.index(font.name), font.style != "normal", font.weight not in (400, "normal"),
        ))
        candidates = [Path(font.fname) for font in system_fonts]
        fallback = ROOT / ".cache" / "research-cjk.ttf"
        fallback.parent.mkdir(exist_ok=True)
        if not fallback.is_file():
            temporary_font = fallback.with_suffix(f".{os.getpid()}.tmp")
            temporary_font.write_bytes(pymupdf.Font("cjk").buffer)
            temporary_font.replace(fallback)
        candidates.append(fallback)

    for path in candidates:
        face = font_manager.get_font(path)
        missing = required.difference(face.get_charmap())
        if missing and missing != {ord("−")}:
            continue
        font_manager.fontManager.addfont(path)
        mpl.rcParams.update({
            "font.family": [face.family_name, "DejaVu Sans"],
            "axes.unicode_minus": not missing,
            "pdf.fonttype": 42,
            "svg.fonttype": "path",
        })
        return face.family_name, path

    raise RuntimeError("No configured font covers the figure text. Set RESEARCH_CJK_FONT to a suitable font file.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract", help="Extract PDF and DOCX text to a UTF-8 CSV")
    extract.add_argument("documents", type=Path, nargs="+")
    extract.add_argument("-o", "--output", type=Path, required=True)
    code = commands.add_parser("code", help="Find keyword-based coding candidates")
    code.add_argument("units", type=Path)
    code.add_argument("codebook", type=Path)
    code.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "extract":
        rows = [row for path in args.documents for row in document_units(path)]
        if not rows:
            parser.error("No extractable text. Image-only PDF pages need OCR first.")
        fields = UNIT_FIELDS
    else:
        rows = list(candidate_codes(read_rows(args.units), read_rows(args.codebook)))
        fields = CODE_FIELDS

    write_rows(args.output, fields, rows)
    print(f"{len(rows)} rows -> {args.output}")


if __name__ == "__main__":
    main()
