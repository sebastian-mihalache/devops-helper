import os
import re
import logging
from fpdf import FPDF

# Reducem logurile verbos ale fontTools (ex: 'bdat NOT subset')
logging.getLogger("fontTools").setLevel(logging.ERROR)
logging.getLogger("fontTools.subset").setLevel(logging.ERROR)

def remove_emojis(text: str) -> str:
    """Elimină emoji-urile ne-suportate din fonturile standard TTF pentru prevenirea erorilor de glyph."""
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002700-\U000027BF"
        "\U0001F900-\U0001F9FF"
        "\U0001FA70-\U0001FAFF"
        "\U00002600-\U000026FF"
        "\U00002B00-\U00002BFF"
        "\uFE0F"
        "\u200D"
        "]+", flags=re.UNICODE
    )
    return emoji_pattern.sub('', text)

def clean_inline_formatting(text: str) -> str:
    """Curăță sintaxa Markdown inline (**, *, `, etc.) pentru afișare text curat."""
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    return text

class CoursePDF(FPDF):
    def __init__(self, title="Material de Curs"):
        super().__init__()
        self.doc_title = title

    def header(self):
        font_family = "Arial" if hasattr(self, 'has_custom_font') and self.has_custom_font else "helvetica"
        self.set_font(font_family, "B", 8)
        self.set_text_color(100, 116, 139)
        header_text = remove_emojis(self.doc_title)
        if len(header_text) > 55:
            header_text = header_text[:52] + "..."
        self.cell(0, 8, f"Cloud & DevOps Career Hub - {header_text}", new_x="LMARGIN", new_y="NEXT", align="R")
        self.set_draw_color(226, 232, 240)
        self.line(15, 18, 195, 18)
        self.ln(4)

    def footer(self):
        font_family = "Arial" if hasattr(self, 'has_custom_font') and self.has_custom_font else "helvetica"
        self.set_y(-15)
        self.set_font(font_family, "I", 8)
        self.set_text_color(148, 163, 184)
        self.cell(0, 10, f"Pagina {self.page_no()}/{{nb}}", new_x="RIGHT", new_y="TOP", align="C")

def render_markdown_to_pdf(pdf: CoursePDF, md_text: str, font_family: str = "Arial", mono_family: str = "Courier"):
    """Randare directă linie-cu-linie a textului Markdown în FPDF2."""
    lines = md_text.split('\n')
    in_code_block = False
    code_lines = []

    for line in lines:
        raw_line = remove_emojis(line)
        stripped = raw_line.strip()

        # Blocuri de cod ```
        if stripped.startswith('```'):
            if in_code_block:
                in_code_block = False
                if code_lines:
                    pdf.ln(2)
                    pdf.set_font(mono_family, size=8)
                    pdf.set_text_color(15, 23, 42)
                    pdf.set_fill_color(248, 250, 252)
                    pdf.set_draw_color(226, 232, 240)
                    
                    code_text = '\n'.join(code_lines).replace('\t', '    ')
                    pdf.set_x(pdf.l_margin)
                    pdf.multi_cell(pdf.epw, 4.2, code_text, border=1, fill=True, align="L")
                    pdf.ln(2)
                    code_lines = []
            else:
                in_code_block = True
                code_lines = []
            continue

        if in_code_block:
            code_lines.append(raw_line)
            continue

        # Linii goale
        if not stripped:
            pdf.ln(2)
            continue

        # Linie separatoare ---
        if stripped == '---':
            pdf.ln(3)
            pdf.set_draw_color(226, 232, 240)
            pdf.line(15, pdf.get_y(), 195, pdf.get_y())
            pdf.ln(3)
            continue

        pdf.set_x(pdf.l_margin)

        # Titluri (Headers)
        if stripped.startswith('# '):
            pdf.ln(4)
            pdf.set_font(font_family, "B", 15)
            pdf.set_text_color(30, 58, 138)
            pdf.multi_cell(pdf.epw, 7, clean_inline_formatting(stripped[2:]))
            pdf.ln(2)
        elif stripped.startswith('## '):
            pdf.ln(3)
            pdf.set_font(font_family, "B", 13)
            pdf.set_text_color(30, 64, 175)
            pdf.multi_cell(pdf.epw, 6, clean_inline_formatting(stripped[3:]))
            pdf.ln(2)
        elif stripped.startswith('### '):
            pdf.ln(2)
            pdf.set_font(font_family, "B", 11)
            pdf.set_text_color(37, 99, 235)
            pdf.multi_cell(pdf.epw, 5.5, clean_inline_formatting(stripped[4:]))
            pdf.ln(1)
        elif stripped.startswith('#### '):
            pdf.ln(2)
            pdf.set_font(font_family, "B", 10)
            pdf.set_text_color(51, 65, 85)
            pdf.multi_cell(pdf.epw, 5, clean_inline_formatting(stripped[5:]))
            pdf.ln(1)
        # Liste cu buline (- sau *)
        elif stripped.startswith('- ') or stripped.startswith('* '):
            pdf.set_font(font_family, "", 9.5)
            pdf.set_text_color(30, 41, 59)
            text_content = clean_inline_formatting(stripped[2:])
            indent = 5
            pdf.set_x(pdf.l_margin + indent)
            pdf.multi_cell(pdf.epw - indent, 5, f"• {text_content}")
        # Liste numerotate (1. 2. etc.)
        elif re.match(r'^\d+\.\s', stripped):
            pdf.set_font(font_family, "", 9.5)
            pdf.set_text_color(30, 41, 59)
            text_content = clean_inline_formatting(stripped)
            indent = 5
            pdf.set_x(pdf.l_margin + indent)
            pdf.multi_cell(pdf.epw - indent, 5, text_content)
        # Paragraf normal
        else:
            pdf.set_font(font_family, "", 9.5)
            pdf.set_text_color(30, 41, 59)
            text_content = clean_inline_formatting(stripped)
            pdf.multi_cell(pdf.epw, 5, text_content)

def setup_pdf_fonts(pdf: CoursePDF):
    """Încarcă fonturile TTF disponibile în sistem pentru suport diacritice românești."""
    possible_regular = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf"
    ]
    possible_bold = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
    ]
    possible_italic = [
        "/System/Library/Fonts/Supplemental/Arial Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf"
    ]
    possible_mono = [
        "/System/Library/Fonts/Supplemental/Courier New.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf"
    ]

    font_added = False
    for r_font in possible_regular:
        if os.path.exists(r_font):
            pdf.add_font("Arial", "", r_font)
            font_added = True
            break

    for b_font in possible_bold:
        if os.path.exists(b_font):
            pdf.add_font("Arial", "B", b_font)
            break

    for i_font in possible_italic:
        if os.path.exists(i_font):
            pdf.add_font("Arial", "I", i_font)
            break

    mono_added = False
    for m_font in possible_mono:
        if os.path.exists(m_font):
            pdf.add_font("CourierNew", "", m_font)
            mono_added = True
            break

    font_family = "Arial" if font_added else "helvetica"
    mono_family = "CourierNew" if mono_added else font_family
    pdf.has_custom_font = font_added

    return font_family, mono_family

def generate_course_pdf(title: str, markdown_content: str) -> bytes:
    """Generează un fișier PDF ca bytes dintr-un titlu și un conținut Markdown."""
    pdf = CoursePDF(title=title)
    pdf.alias_nb_pages()
    pdf.set_margins(15, 20, 15)

    font_family, mono_family = setup_pdf_fonts(pdf)

    pdf.add_page()

    # Banner Titlu
    pdf.set_font(font_family, "B", 18)
    pdf.set_text_color(30, 58, 138)
    clean_title = remove_emojis(title)
    pdf.multi_cell(pdf.epw, 8, clean_title)
    pdf.ln(3)

    pdf.set_draw_color(37, 99, 235)
    pdf.set_line_width(0.8)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.set_line_width(0.2)
    pdf.ln(5)

    # Randare Markdown
    render_markdown_to_pdf(pdf, markdown_content, font_family=font_family, mono_family=mono_family)

    return bytes(pdf.output())

def generate_combined_course_pdf(project_title: str, study_plan: str = "", doc_content: str = "", labs_content: str = "") -> bytes:
    """Generează un PDF complet al cursului combinând Planul de Studiu, Notele de Curs și Laboratoarele."""
    pdf = CoursePDF(title=f"Curs Complet - {project_title}")
    pdf.alias_nb_pages()
    pdf.set_margins(15, 20, 15)

    font_family, mono_family = setup_pdf_fonts(pdf)

    # Pagina 1: Coperta / Titlul
    pdf.add_page()
    pdf.ln(20)
    pdf.set_font(font_family, "B", 24)
    pdf.set_text_color(30, 58, 138)
    pdf.multi_cell(pdf.epw, 10, remove_emojis(project_title), align="C")
    pdf.ln(5)
    
    pdf.set_font(font_family, "", 12)
    pdf.set_text_color(71, 85, 105)
    pdf.multi_cell(pdf.epw, 6, "Pachet Complet de Învățare & Pregătire Interviu DevOps", align="C")
    pdf.ln(10)

    pdf.set_draw_color(37, 99, 235)
    pdf.set_line_width(1.0)
    pdf.line(30, pdf.get_y(), 180, pdf.get_y())
    pdf.set_line_width(0.2)
    pdf.ln(15)

    # Secțiunea 1: Plan de Studiu
    if study_plan:
        pdf.set_font(font_family, "B", 16)
        pdf.set_text_color(30, 64, 175)
        pdf.multi_cell(pdf.epw, 8, "1. Plan de Studiu & Întrebări Pregătitoare")
        pdf.ln(3)
        render_markdown_to_pdf(pdf, study_plan, font_family=font_family, mono_family=mono_family)
        pdf.add_page()

    # Secțiunea 2: Note de Curs
    if doc_content:
        pdf.set_font(font_family, "B", 16)
        pdf.set_text_color(30, 64, 175)
        pdf.multi_cell(pdf.epw, 8, "2. Note de Curs Detaliate")
        pdf.ln(3)
        render_markdown_to_pdf(pdf, doc_content, font_family=font_family, mono_family=mono_family)
        pdf.add_page()

    # Secțiunea 3: Laboratoare Practice
    if labs_content:
        pdf.set_font(font_family, "B", 16)
        pdf.set_text_color(30, 64, 175)
        pdf.multi_cell(pdf.epw, 8, "3. Laboratoare Practice Hands-on")
        pdf.ln(3)
        render_markdown_to_pdf(pdf, labs_content, font_family=font_family, mono_family=mono_family)

    return bytes(pdf.output())
