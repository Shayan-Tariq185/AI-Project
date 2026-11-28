"""Export the project report and slide source to editable Office documents."""
from pathlib import Path
import re

from docx import Document
from docx.shared import Inches as WordInches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt


DELIVERY = Path(__file__).resolve().parent
TEAM = ("Muhammad Shayan Tariq · M1 · [Student ID]",
        "Mahrukh Masroor · M2 · [Student ID]",
        "Ahmad Jamal · M3 · [Student ID]")
FONT = DELIVERY.parent / "assets" / "fonts" / "space-grotesk.ttf"
IMAGE = re.compile(r"!\[(.*?)\]\((.*?)\)")
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def plain(text):
    def render_link(match):
        name, destination = match.groups()
        return f"{name} ({destination})" if destination.startswith("https://") else f"{name} ({destination})"

    return LINK.sub(render_link, text).replace("**", "").replace("`", "")


def architecture():
    picture = Image.new("RGB", (1350, 580), "#f4f7fb")
    draw = ImageDraw.Draw(picture)
    title_font = ImageFont.truetype(str(FONT), 34)
    box_font = ImageFont.truetype(str(FONT), 24)
    draw.text((48, 36), "APEX academic inference architecture", font=title_font, fill="#102136")
    boxes = [
        (48, 125, 423, 260, "Historical source snapshot\nTiming, qualifying, weather\nOfficial starting grid"),
        (487, 125, 862, 260, "Stage features and labels\nWhole-weekend splits\nTrain and validate"),
        (926, 125, 1301, 260, "Persisted sklearn pipelines\nTwo Random Forest stages\nPractice Linear Regression"),
        (48, 365, 423, 500, "Synthetic demo workspace\nForecast, archive and lap\nIllustrative computations"),
        (487, 365, 862, 500, "Contract v2 gates\nEvidence and approvals\nRelease pending"),
        (926, 365, 1301, 500, "Experimental Streamlit\nReplay and public sources\nHash-linked event evidence"),
    ]
    for left, top, right, bottom, contents in boxes:
        draw.rounded_rectangle((left, top, right, bottom), radius=15, fill="#13253d")
        bounds = draw.multiline_textbbox((left + 18, top + 21), contents, font=box_font, spacing=6)
        if bounds[2] > right - 12 or bounds[3] > bottom - 12:
            raise ValueError(f"Architecture text overflows its box: {contents}")
        draw.multiline_text((left + 18, top + 21), contents, font=box_font, fill="white", spacing=6)
    for x in (423, 862):
        draw.line((x + 8, 193, x + 55, 193), fill="#aa1837", width=4)
        draw.polygon([(x + 55, 193), (x + 44, 186), (x + 44, 200)], fill="#aa1837")
    draw.line((1114, 270, 1114, 352), fill="#aa1837", width=4)
    draw.polygon([(1114, 352), (1106, 341), (1122, 341)], fill="#aa1837")
    draw.text((48, 529), "Sources: F1Archive timing and classification; Formula 1 official grids. Figure: APEX team.", font=box_font, fill="#102136")
    picture.save(DELIVERY / "architecture.png")


def report():
    document = Document()
    document.core_properties.title = "AI2002 F1 Race Prediction and Analytics Dashboard"
    document.core_properties.subject = "Two historical machine learning experiments"
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    source = (DELIVERY / "PROJECT_REPORT_DRAFT.md").read_text(encoding="utf-8").splitlines()
    document.add_paragraph()
    title = document.add_heading("APEX", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for line in ("AI2002 · F1 Race Prediction and Analytics Dashboard", "Final project report",
                 *TEAM, "Submission target · 6 December 2026"):
        paragraph = document.add_paragraph(line)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.add_page_break()
    widths_by_header = {
        "Workflow": (1.3, 1.12, 2.1, 1.48),
        "Stage or comparator": (1.8, .69, .73, .61, .72, 1.45),
        "Estimator": (1.35, .7, .7, .6, 1.25, 1.4),
    }
    table_lines = []
    for line in [*source, ""]:
        if line.startswith("|"):
            table_lines.append([plain(cell.strip()) for cell in line.strip("|").split("|")])
            continue
        if table_lines:
            table = document.add_table(rows=0, cols=len(table_lines[0]))
            table.style = "Light Shading Accent 1"
            widths = widths_by_header.get(table_lines[0][0])
            if widths and len(widths) == len(table.columns):
                table.autofit = False
                for column, width in zip(table.columns, widths, strict=True):
                    column.width = WordInches(width)
            else:
                widths = (None,) * len(table.columns)
            for data in [table_lines[0], *table_lines[2:]]:
                row = table.add_row()
                props = row._tr.get_or_add_trPr()
                props.append(OxmlElement("w:cantSplit"))
                header = len(table.rows) == 1
                if header:
                    props.append(OxmlElement("w:tblHeader"))
                for cell, value, width in zip(row.cells, data, widths, strict=True):
                    cell.text = value
                    if width:
                        cell.width = WordInches(width)
                    if header:
                        cell.paragraphs[0].paragraph_format.keep_with_next = True
            document.add_paragraph()
            table_lines.clear()
        if not line:
            continue
        image = IMAGE.fullmatch(line)
        if image:
            document.add_picture(str(DELIVERY / image[2]), width=WordInches(5.8))
            document.paragraphs[-1].paragraph_format.keep_with_next = True
            document.add_paragraph(image[1], style="Caption")
        elif line.startswith("# "):
            document.add_heading(plain(line[2:]), level=0)
        elif line.startswith("## "):
            heading = document.add_heading(plain(line[3:]), level=1)
            if line == "## Dashboard and acceptance":
                heading.paragraph_format.page_break_before = True
        elif line.startswith("- "):
            document.add_paragraph(plain(line[2:]), style="List Bullet")
        else:
            document.add_paragraph(plain(line))
    document.save(DELIVERY / "AI2002_APEX_Final_Report.docx")


def slides():
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    deck.core_properties.title = "APEX · AI2002"
    outline = (DELIVERY / "PRESENTATION_OUTLINE.md").read_text(encoding="utf-8")
    for section in outline.split("\n## ")[1:]:
        title, body = section.split("\n", 1)
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = RGBColor.from_string("101824")
        title_box = slide.shapes.add_textbox(Inches(.65), Inches(.25), Inches(12), Inches(.8))
        paragraph = title_box.text_frame.paragraphs[0]
        paragraph.text = title
        paragraph.font.size = Pt(36)
        paragraph.font.bold = True
        paragraph.font.color.rgb = RGBColor.from_string("FFFFFF")
        figures = [IMAGE.fullmatch(line) for line in body.splitlines() if line.startswith("![")]
        if figures:
            for index, figure in enumerate(figures):
                path = DELIVERY / figure[2]
                with Image.open(path) as picture:
                    ratio = picture.width / picture.height
                top = 1.25 + 2.9 * index
                max_height = 2.1 if len(figures) > 1 else 5.2
                height = min(max_height, 11.9 / ratio)
                width = ratio * height
                caption = slide.shapes.add_textbox(Inches(.72), Inches(top), Inches(11.85), Inches(.36))
                line = caption.text_frame.paragraphs[0]
                line.text = figure[1]
                line.font.size = Pt(16)
                line.font.color.rgb = RGBColor.from_string("E8EDF6")
                slide.shapes.add_picture(str(path), Inches((13.333 - width) / 2), Inches(top + .45),
                                         width=Inches(width), height=Inches(height))
            continue
        text_box = slide.shapes.add_textbox(Inches(.72), Inches(1.45), Inches(11.85), Inches(5.5))
        text_box.text_frame.word_wrap = True
        items = [plain(line[2:]) for line in body.splitlines() if line.startswith("- ")]
        if title.startswith("APEX"):
            items.extend(TEAM)
        for index, item in enumerate(items):
            p = text_box.text_frame.add_paragraph() if index else text_box.text_frame.paragraphs[0]
            p.text = "•  " + item
            p.font.size = Pt(22)
            p.font.color.rgb = RGBColor.from_string("E8EDF6")
            p.space_after = Pt(17)
    deck.save(DELIVERY / "AI2002_APEX_Presentation.pptx")


if __name__ == "__main__":
    architecture()
    report()
    slides()
