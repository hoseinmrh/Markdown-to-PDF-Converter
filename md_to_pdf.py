"""Convert a Markdown file to PDF with ReportLab.

Dependencies:
    pip install reportlab matplotlib

Usage:
    python md_to_pdf.py Docs/test.md
    python md_to_pdf.py Docs/test.md output.pdf
    python md_to_pdf.py Docs/test.md --font "Times New Roman"
    python md_to_pdf.py Docs/test.md --color-scheme warm --page-size LETTER
"""

from __future__ import annotations

import argparse
import html
import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path


PAGE_SIZE_CHOICES = ("A4", "LETTER", "LEGAL")


@dataclass(frozen=True)
class Theme:
    title: str
    subtitle: str
    body: str
    math: str
    hr: str
    table_header_bg: str
    table_header_text: str
    table_grid: str
    table_box: str
    table_alt_row: str
    code_bg: str


COLOR_SCHEMES = {
    "classic": Theme(
        title="#102a43",
        subtitle="#243b53",
        body="#1f2933",
        math="#1f2933",
        hr="#d9e2ec",
        table_header_bg="#e9f2f9",
        table_header_text="#102a43",
        table_grid="#bcccdc",
        table_box="#9fb3c8",
        table_alt_row="#f8fbfd",
        code_bg="#f0f4f8",
    ),
    "mono": Theme(
        title="#222222",
        subtitle="#444444",
        body="#2f2f2f",
        math="#2f2f2f",
        hr="#d0d0d0",
        table_header_bg="#efefef",
        table_header_text="#222222",
        table_grid="#c9c9c9",
        table_box="#b3b3b3",
        table_alt_row="#fafafa",
        code_bg="#f3f3f3",
    ),
    "warm": Theme(
        title="#5c2e00",
        subtitle="#7a3e00",
        body="#3f2a1d",
        math="#3f2a1d",
        hr="#e8d8c3",
        table_header_bg="#fff1e3",
        table_header_text="#5c2e00",
        table_grid="#e4c9a8",
        table_box="#d8b58f",
        table_alt_row="#fffbf6",
        code_bg="#fff6ec",
    ),
}


def import_dependencies():
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
        from reportlab.lib.pagesizes import A4, LEGAL, LETTER
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Image
        from reportlab.platypus import (
            HRFlowable,
            ListFlowable,
            ListItem,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        import matplotlib.pyplot as plt
        from matplotlib import font_manager
        from matplotlib.font_manager import FontProperties
    except ImportError as error:
        missing_package = error.name or "reportlab/matplotlib"
        raise SystemExit(
            f"Missing dependency: {missing_package}\n"
            "Install dependencies with: pip install reportlab matplotlib"
        ) from error

    return {
        "A4": A4,
        "LETTER": LETTER,
        "LEGAL": LEGAL,
        "colors": colors,
        "getSampleStyleSheet": getSampleStyleSheet,
        "HRFlowable": HRFlowable,
        "Image": Image,
        "ListFlowable": ListFlowable,
        "ListItem": ListItem,
        "Paragraph": Paragraph,
        "ParagraphStyle": ParagraphStyle,
        "TTFont": TTFont,
        "SimpleDocTemplate": SimpleDocTemplate,
        "Spacer": Spacer,
        "Table": Table,
        "TableStyle": TableStyle,
        "TA_CENTER": TA_CENTER,
        "TA_JUSTIFY": TA_JUSTIFY,
        "TA_LEFT": TA_LEFT,
        "TA_RIGHT": TA_RIGHT,
        "FontProperties": FontProperties,
        "font_manager": font_manager,
        "plt": plt,
        "pdfmetrics": pdfmetrics,
        "mm": mm,
    }


def normalize_math(math_text: str) -> str:
    return re.sub(r"\\text\{([^{}]+)\}", r"\\mathrm{\1}", math_text.strip())


def math_image(math_text: str, reportlab, display: bool, theme: Theme):
    plt = reportlab["plt"]
    Image = reportlab["Image"]
    Spacer = reportlab["Spacer"]

    figure = plt.figure(figsize=(0.01, 0.01))
    figure.patch.set_alpha(0)
    text = figure.text(
        0,
        0,
        f"${normalize_math(math_text)}$",
        fontsize=14 if display else 10.5,
        color=theme.math,
    )
    figure.canvas.draw()
    bbox = text.get_window_extent()
    width = max(bbox.width / figure.dpi, 0.05)
    height = max(bbox.height / figure.dpi, 0.05)
    figure.set_size_inches(width, height)

    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=220, transparent=True, bbox_inches="tight", pad_inches=0.03)
    plt.close(figure)
    buffer.seek(0)

    image = Image(buffer)
    image.drawWidth = image.imageWidth * 72 / 220
    image.drawHeight = image.imageHeight * 72 / 220
    if display:
        image.hAlign = "CENTER"
        return [Spacer(1, 4), image, Spacer(1, 8)]

    image.vAlign = "MIDDLE"
    return image


def markdown_image(image_path: str, markdown_dir: Path, reportlab, page_size):
    Image = reportlab["Image"]
    Spacer = reportlab["Spacer"]
    mm = reportlab["mm"]

    resolved_path = (markdown_dir / image_path).resolve()
    if not resolved_path.exists():
        raise FileNotFoundError(f"Image not found: {resolved_path}")

    image = Image(str(resolved_path))
    max_width = page_size[0] - (36 * mm)
    if image.imageWidth > max_width:
        scale = max_width / image.imageWidth
        image.drawWidth = max_width
        image.drawHeight = image.imageHeight * scale
    else:
        image.drawWidth = image.imageWidth
        image.drawHeight = image.imageHeight

    image.hAlign = "CENTER"
    return [Spacer(1, 6), image, Spacer(1, 8)]


def _preferred_families(font_option: str) -> list[str]:
    option = font_option.strip()
    if not option or option.lower() == "serif":
        return ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]
    if option.lower() == "sans":
        return ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"]
    if option.lower() == "mono":
        return ["Courier New", "Courier", "Liberation Mono", "DejaVu Sans Mono"]
    return [option, "Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]


def register_fonts(reportlab, font_option: str) -> None:
    pdfmetrics = reportlab["pdfmetrics"]
    TTFont = reportlab["TTFont"]
    FontProperties = reportlab["FontProperties"]
    font_manager = reportlab["font_manager"]

    preferred_family = _preferred_families(font_option)
    fonts = {
        "DocSans": FontProperties(family=preferred_family, weight="normal", style="normal"),
        "DocSans-Bold": FontProperties(family=preferred_family, weight="bold", style="normal"),
        "DocSans-Italic": FontProperties(family=preferred_family, weight="normal", style="italic"),
        "DocSans-BoldItalic": FontProperties(family=preferred_family, weight="bold", style="italic"),
    }
    for reportlab_name, font_properties in fonts.items():
        if reportlab_name in pdfmetrics.getRegisteredFontNames():
            continue

        font_path = font_manager.findfont(font_properties, fallback_to_default=True)
        pdfmetrics.registerFont(TTFont(reportlab_name, font_path))

    pdfmetrics.registerFontFamily(
        "DocSans",
        normal="DocSans",
        bold="DocSans-Bold",
        italic="DocSans-Italic",
        boldItalic="DocSans-BoldItalic",
    )


def inline_segments(text: str) -> list[tuple[str, str]]:
    segments: list[tuple[str, str]] = []
    position = 0
    for match in re.finditer(r"(?<!\\)\$([^$]+?)(?<!\\)\$", text):
        if match.start() > position:
            segments.append(("text", text[position : match.start()]))
        segments.append(("math", match.group(1)))
        position = match.end()

    if position < len(text):
        segments.append(("text", text[position:]))

    return segments or [("text", text)]


def inline_math_markup(math_text: str) -> str:
    greek_letters = {
        "alpha": "a",
        "beta": "b",
        "gamma": "g",
        "delta": "d",
        "epsilon": "e",
        "lambda": "l",
        "mu": "m",
        "pi": "p",
        "sigma": "s",
        "Sigma": "S",
        "theta": "th",
        "omega": "w",
    }

    text = html.escape(normalize_math(math_text))
    text = re.sub(r"\\mathrm\{([^{}]+)\}", r"\1", text)
    for name, replacement in greek_letters.items():
        text = text.replace(f"\\{name}", replacement)

    text = re.sub(r"\^\{([^{}]+)\}", r"<super>\1</super>", text)
    text = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", text)
    text = re.sub(r"\^([A-Za-z0-9])", r"<super>\1</super>", text)
    text = re.sub(r"_([A-Za-z0-9])", r"<sub>\1</sub>", text)
    return f"<font name='DocSans-Italic'>{text}</font>"


def format_inline(text: str) -> str:
    math_parts: list[str] = []
    code_parts: list[str] = []

    def stash_math(match: re.Match[str]) -> str:
        math_parts.append(inline_math_markup(match.group(1)))
        return f"@@MATH{len(math_parts) - 1}@@"

    def stash_code(match: re.Match[str]) -> str:
        code_text = html.escape(match.group(1))
        code_parts.append(f"<font name='Courier'>{code_text}</font>")
        return f"@@CODE{len(code_parts) - 1}@@"

    text = re.sub(r"(?<!\\)\$([^$]+?)(?<!\\)\$", stash_math, text.strip())
    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = html.escape(text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"__([^_]+)__", r"<b>\1</b>", text)
    text = re.sub(r"(?<!_)_([^_]+)_(?!_)", r"<i>\1</i>", text)
    for index, code_markup in enumerate(code_parts):
        text = text.replace(f"@@CODE{index}@@", code_markup)
    for index, math_markup in enumerate(math_parts):
        text = text.replace(f"@@MATH{index}@@", math_markup)
    return text


def formatted_flowables(text: str, reportlab, body_style) -> list:
    Paragraph = reportlab["Paragraph"]
    return [Paragraph(format_inline(text), body_style)]


def split_table_row(line: str) -> list[str]:
    trimmed = line.strip()
    if trimmed.startswith("|"):
        trimmed = trimmed[1:]
    if trimmed.endswith("|"):
        trimmed = trimmed[:-1]
    return [cell.strip() for cell in trimmed.split("|")]


def trim_trailing_empty_cells(cells: list[str]) -> list[str]:
    trimmed = list(cells)
    while len(trimmed) > 1 and trimmed[-1] == "":
        trimmed.pop()
    return trimmed


def normalize_table_cells(cells: list[str], column_count: int, fill: str = "") -> list[str]:
    trimmed = trim_trailing_empty_cells(cells)
    if len(trimmed) < column_count:
        return trimmed + [fill] * (column_count - len(trimmed))
    if len(trimmed) > column_count:
        return trimmed[: column_count - 1] + [" | ".join(trimmed[column_count - 1 :])]
    return trimmed


def is_table_divider(line: str) -> bool:
    cells = trim_trailing_empty_cells(split_table_row(line))
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def table_alignment(cell: str) -> str:
    if cell.startswith(":") and cell.endswith(":"):
        return "CENTER"
    if cell.endswith(":"):
        return "RIGHT"
    return "LEFT"


def markdown_table(table_lines: list[str], reportlab, styles, page_size, theme: Theme) -> list:
    Table = reportlab["Table"]
    TableStyle = reportlab["TableStyle"]
    Paragraph = reportlab["Paragraph"]
    Spacer = reportlab["Spacer"]
    colors = reportlab["colors"]
    mm = reportlab["mm"]

    if len(table_lines) < 2 or not is_table_divider(table_lines[1]):
        return [Paragraph(format_inline(" ".join(table_lines)), styles["BodyTextCustom"])]

    headers = trim_trailing_empty_cells(split_table_row(table_lines[0]))
    divider = trim_trailing_empty_cells(split_table_row(table_lines[1]))
    rows = [trim_trailing_empty_cells(split_table_row(line)) for line in table_lines[2:]]
    column_count = max(
        len(headers),
        len(divider),
        max((len(row) for row in rows), default=0),
    )
    if column_count == 0:
        return [Paragraph(format_inline(" ".join(table_lines)), styles["BodyTextCustom"])]

    headers = normalize_table_cells(headers, column_count)
    divider = normalize_table_cells(divider, column_count, fill="---")
    rows = [normalize_table_cells(row, column_count) for row in rows]
    alignments = [table_alignment(cell) for cell in divider]

    table_data = [
        [Paragraph(format_inline(cell), styles["TableHeader"]) for cell in headers],
        *[
            [Paragraph(format_inline(cell), styles["TableCell"]) for cell in row]
            for row in rows
        ],
    ]

    available_width = page_size[0] - (36 * mm)
    col_width = available_width / column_count
    table = Table(table_data, colWidths=[col_width] * column_count, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(theme.table_header_bg)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(theme.table_header_text)),
                ("FONTNAME", (0, 0), (-1, 0), "DocSans-Bold"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(theme.table_grid)),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor(theme.table_box)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
                ("TOPPADDING", (0, 1), (-1, -1), 6),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor(theme.table_alt_row)],
                ),
            ]
        )
    )
    for index, alignment in enumerate(alignments):
        table.setStyle(TableStyle([("ALIGN", (index, 0), (index, -1), alignment)]))

    return [Spacer(1, 6), table, Spacer(1, 10)]


def build_styles(reportlab, theme: Theme):
    styles = reportlab["getSampleStyleSheet"]()
    ParagraphStyle = reportlab["ParagraphStyle"]
    colors = reportlab["colors"]
    TA_CENTER = reportlab["TA_CENTER"]
    TA_JUSTIFY = reportlab["TA_JUSTIFY"]

    styles.add(
        ParagraphStyle(
            name="TitleHeading",
            parent=styles["Title"],
            fontName="DocSans-Bold",
            fontSize=18,
            leading=22,
            spaceAfter=14,
            textColor=colors.HexColor(theme.title),
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontName="DocSans-Bold",
            fontSize=13,
            leading=16,
            spaceBefore=12,
            spaceAfter=6,
            textColor=colors.HexColor(theme.title),
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubHeading",
            parent=styles["Heading3"],
            fontName="DocSans-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=8,
            spaceAfter=4,
            textColor=colors.HexColor(theme.subtitle),
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyTextCustom",
            parent=styles["BodyText"],
            fontName="DocSans",
            fontSize=10.5,
            leading=15,
            spaceAfter=7,
            textColor=colors.HexColor(theme.body),
            alignment=TA_JUSTIFY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["BodyText"],
            fontName="DocSans-Bold",
            fontSize=10,
            leading=12,
            textColor=colors.HexColor(theme.table_header_text),
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableCell",
            parent=styles["BodyText"],
            fontName="DocSans",
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor(theme.body),
        )
    )
    styles.add(
        ParagraphStyle(
            name="CodeBlock",
            parent=styles["Code"],
            fontName="Courier",
            fontSize=8.5,
            leading=11,
            leftIndent=8,
            rightIndent=8,
            spaceBefore=5,
            spaceAfter=8,
            backColor=colors.HexColor(theme.code_bg),
        )
    )
    return styles


def flush_paragraph(paragraph_lines: list[str], story: list, reportlab, body_style) -> None:
    if not paragraph_lines:
        return

    story.extend(formatted_flowables(" ".join(paragraph_lines), reportlab, body_style))
    paragraph_lines.clear()


def flush_list(items: list[str], story: list, reportlab, body_style, ordered: bool) -> None:
    if not items:
        return

    ListFlowable = reportlab["ListFlowable"]
    ListItem = reportlab["ListItem"]
    story.append(
        ListFlowable(
            [ListItem(formatted_flowables(item, reportlab, body_style)[0]) for item in items],
            bulletType="1" if ordered else "bullet",
            leftIndent=18,
        )
    )
    items.clear()


def flush_table(table_lines: list[str], story: list, reportlab, styles, page_size, theme: Theme) -> None:
    if not table_lines:
        return

    story.extend(markdown_table(table_lines, reportlab, styles, page_size, theme))
    table_lines.clear()


def is_table_line(line: str) -> bool:
    return line.startswith("|") and line.endswith("|") and line.count("|") >= 2


def markdown_to_story(markdown_text: str, reportlab, markdown_dir: Path, page_size, font: str, theme: Theme):
    register_fonts(reportlab, font)

    Paragraph = reportlab["Paragraph"]
    Spacer = reportlab["Spacer"]
    HRFlowable = reportlab["HRFlowable"]
    colors = reportlab["colors"]
    styles = build_styles(reportlab, theme)

    story = []
    paragraph_lines: list[str] = []
    list_items: list[str] = []
    table_lines: list[str] = []
    ordered_list = False
    in_code_block = False
    in_math_block = False
    code_lines: list[str] = []
    math_lines: list[str] = []

    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()

        if line.strip().startswith("```"):
            if in_code_block:
                story.append(Paragraph("<br/>".join(html.escape(item) for item in code_lines), styles["CodeBlock"]))
                code_lines.clear()
            in_code_block = not in_code_block
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        stripped = line.strip()
        if stripped.startswith("$$"):
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            flush_table(table_lines, story, reportlab, styles, page_size, theme)
            math_lines.append(stripped.removeprefix("$$"))
            if stripped.endswith("$$") and len(stripped) > 2:
                math_lines[-1] = math_lines[-1].removesuffix("$$")
                story.extend(math_image(" ".join(math_lines), reportlab, display=True, theme=theme))
                math_lines.clear()
            else:
                in_math_block = True
            continue

        if in_math_block:
            if stripped.endswith("$$"):
                math_lines.append(stripped.removesuffix("$$"))
                story.extend(math_image(" ".join(math_lines), reportlab, display=True, theme=theme))
                math_lines.clear()
                in_math_block = False
            else:
                math_lines.append(stripped)
            continue

        if not stripped:
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            flush_table(table_lines, story, reportlab, styles, page_size, theme)
            continue

        if is_table_line(stripped):
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            table_lines.append(stripped)
            continue

        flush_table(table_lines, story, reportlab, styles, page_size, theme)

        image_match = re.match(r"^!\[[^\]]*\]\(([^)]+)\)$", stripped)
        if image_match:
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            story.extend(markdown_image(image_match.group(1), markdown_dir, reportlab, page_size))
            continue

        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", stripped):
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            story.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor(theme.hr), spaceAfter=8))
            continue

        heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading_match:
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            level = len(heading_match.group(1))
            style_name = "TitleHeading" if level == 1 else "SectionHeading" if level == 2 else "SubHeading"
            story.append(Paragraph(format_inline(heading_match.group(2)), styles[style_name]))
            continue

        bullet_match = re.match(r"^[-*+]\s+(.+)$", stripped)
        ordered_match = re.match(r"^\d+\.\s+(.+)$", stripped)
        if bullet_match or ordered_match:
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            is_ordered = ordered_match is not None
            if list_items and ordered_list != is_ordered:
                flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            ordered_list = is_ordered
            list_items.append((ordered_match or bullet_match).group(1))
            continue

        quote_match = re.match(r"^>\s*(.+)$", stripped)
        if quote_match:
            flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
            flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
            story.extend(formatted_flowables(quote_match.group(1), reportlab, styles["Italic"]))
            continue

        paragraph_lines.append(stripped)

    flush_paragraph(paragraph_lines, story, reportlab, styles["BodyTextCustom"])
    flush_list(list_items, story, reportlab, styles["BodyTextCustom"], ordered_list)
    flush_table(table_lines, story, reportlab, styles, page_size, theme)
    if code_lines:
        story.append(Paragraph("<br/>".join(html.escape(item) for item in code_lines), styles["CodeBlock"]))
    if math_lines:
        story.extend(math_image(" ".join(math_lines), reportlab, display=True, theme=theme))
    story.append(Spacer(1, 1))
    return story


def resolve_page_size(reportlab, page_size_name: str):
    name = page_size_name.upper()
    if name not in PAGE_SIZE_CHOICES:
        raise ValueError(f"Unsupported page size: {page_size_name}")
    return reportlab[name]


def resolve_color_scheme(name: str) -> Theme:
    key = name.lower()
    if key not in COLOR_SCHEMES:
        raise ValueError(f"Unsupported color scheme: {name}")
    return COLOR_SCHEMES[key]


def markdown_to_pdf(
    input_path: Path,
    output_path: Path,
    *,
    font: str = "serif",
    color_scheme: str = "classic",
    page_size_name: str = "A4",
) -> None:
    reportlab = import_dependencies()

    if not input_path.exists():
        raise FileNotFoundError(f"Markdown file not found: {input_path}")

    markdown_text = input_path.read_text(encoding="utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    page_size = resolve_page_size(reportlab, page_size_name)
    theme = resolve_color_scheme(color_scheme)

    document = reportlab["SimpleDocTemplate"](
        str(output_path),
        pagesize=page_size,
        rightMargin=18 * reportlab["mm"],
        leftMargin=18 * reportlab["mm"],
        topMargin=20 * reportlab["mm"],
        bottomMargin=20 * reportlab["mm"],
    )
    document.build(markdown_to_story(markdown_text, reportlab, input_path.parent, page_size, font, theme))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert Markdown to PDF.")
    parser.add_argument(
        "input",
        type=Path,
        help="Markdown file to convert.",
    )
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        help="PDF output path. Defaults to the input path with a .pdf suffix.",
    )
    parser.add_argument(
        "--font",
        default="serif",
        help='Font family: preset ("serif", "sans", "mono") or an installed font name.',
    )
    parser.add_argument(
        "--color-scheme",
        default="classic",
        choices=sorted(COLOR_SCHEMES.keys()),
        help="Color theme for headings, tables, and code blocks.",
    )
    parser.add_argument(
        "--page-size",
        default="A4",
        choices=PAGE_SIZE_CHOICES,
        help="PDF page size.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = args.input
    output_path = args.output or input_path.with_suffix(".pdf")

    markdown_to_pdf(
        input_path,
        output_path,
        font=args.font,
        color_scheme=args.color_scheme,
        page_size_name=args.page_size,
    )
    print(f"Created PDF: {output_path}")


if __name__ == "__main__":
    main()
