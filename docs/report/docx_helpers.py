"""
Thin layer over python-docx used to build the project report.

Keeps numbering of figures and tables per chapter (Figure 6.3, Table 4.2),
adds Word fields for the table of contents, list of figures/tables and page
numbers (press F9 / "Update field" in Word after opening the document).
"""
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BLUE = RGBColor(0x0D, 0x47, 0xA1)
FONT = "Times New Roman"
CODE_FONT = "Consolas"


def _field(paragraph, instruction, placeholder=""):
    """Insert a Word field (TOC, PAGE, SEQ...) into ``paragraph``."""
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")  # ask Word to refresh on open
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = placeholder
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, text, end):
        run._r.append(el)
    return run


def _shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


class Report:
    def __init__(self):
        self.doc = Document()
        self.chapter = 0
        self.fig_no = 0
        self.tab_no = 0
        self._setup_styles()
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.2)
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
        self.doc.settings.element.append(self._update_fields_on_open())

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _update_fields_on_open():
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        return el

    def _setup_styles(self):
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        pf = normal.paragraph_format
        pf.space_after = Pt(6)
        pf.line_spacing = 1.15
        for level, size in ((1, 18), (2, 14), (3, 12.5)):
            h = st[f"Heading {level}"]
            h.font.name = FONT
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = BLUE if level < 3 else RGBColor(0x1A, 0x1A, 0x1A)
            h.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
            h.element.rPr.rFonts.set(qn("w:ascii"), FONT)
            h.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
            h.paragraph_format.space_before = Pt(18 if level == 1 else 12)
            h.paragraph_format.space_after = Pt(8)
            h.paragraph_format.keep_with_next = True
        cap = st["Caption"]
        cap.font.name = FONT
        cap.font.size = Pt(10.5)
        cap.font.bold = True
        cap.font.italic = False
        cap.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)

    def footer_page_numbers(self, section=None):
        section = section or self.doc.sections[-1]
        p = section.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.text = ""
        _field(p, "PAGE", "1")

    # --------------------------------------------------------------- blocks
    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    @staticmethod
    def set_numbering(section, fmt="decimal", start=1):
        """Page-number format of a section: decimal, lowerRoman ..."""
        pg = OxmlElement("w:pgNumType")
        pg.set(qn("w:start"), str(start))
        pg.set(qn("w:fmt"), fmt)
        section._sectPr.append(pg)

    def new_section(self, restart_numbering=False, fmt="decimal"):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        sec.footer.is_linked_to_previous = False
        if restart_numbering:
            self.set_numbering(sec, fmt)
        self.footer_page_numbers(sec)
        self._fresh_section = True  # a section break already starts a new page
        return sec

    def chapter_heading(self, title, new_page=True):
        if new_page and not getattr(self, "_fresh_section", False):
            self.page_break()
        self._fresh_section = False
        self.chapter += 1
        self.fig_no = self.tab_no = 0
        return self.doc.add_heading(f"Chapter {self.chapter}  {title}", level=1)

    def unnumbered_heading(self, title, new_page=True, toc=True):
        if new_page:
            self.page_break()
        if toc:
            return self.doc.add_heading(title, level=1)
        p = self.doc.add_paragraph()
        r = p.add_run(title)
        r.bold, r.font.size, r.font.color.rgb = True, Pt(18), BLUE
        return p

    def h2(self, text):
        return self.doc.add_heading(text, level=2)

    def h3(self, text):
        return self.doc.add_heading(text, level=3)

    def para(self, text, bold_lead=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, italic=False, size=None):
        p = self.doc.add_paragraph()
        p.alignment = align
        if bold_lead:
            r = p.add_run(bold_lead + " ")
            r.bold = True
        self._rich(p, text, italic=italic, size=size)
        return p

    @staticmethod
    def _rich(p, text, italic=False, size=None):
        """Very small markup: **bold** and `code` inside a paragraph."""
        import re
        for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))", text):
            if not part:
                continue
            if part.startswith("**"):
                r = p.add_run(part[2:-2])
                r.bold = True
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                r = p.add_run(part[1:-1])
                r.italic = True
            elif part.startswith("`"):
                r = p.add_run(part[1:-1])
                r.font.name = CODE_FONT
                r.font.size = Pt(10.5)
            else:
                r = p.add_run(part)
            if italic:
                r.italic = True
            if size:
                r.font.size = Pt(size)

    def bullets(self, items, numbered=False):
        style = "List Number" if numbered else "List Bullet"
        for item in items:
            p = self.doc.add_paragraph(style=style)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_after = Pt(3)
            if isinstance(item, tuple):
                r = p.add_run(item[0] + ": ")
                r.bold = True
                self._rich(p, item[1])
            else:
                self._rich(p, item)

    def code(self, text, size=8.5):
        """Monospaced, shaded block (one table cell, so it never splits oddly)."""
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = t.rows[0].cells[0]
        _shade(cell, "F3F5F8")
        cell.paragraphs[0].text = ""
        lines = text.rstrip("\n").split("\n")
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        for i, line in enumerate(lines):
            r = p.add_run(line.replace("\t", "    "))
            r.font.name = CODE_FONT
            r.font.size = Pt(size)
            r._element.rPr.rFonts.set(qn("w:eastAsia"), CODE_FONT)
            if i < len(lines) - 1:
                r.add_break()
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def caption(self, kind, text):
        if kind == "Figure":
            self.fig_no += 1
            label = f"Figure {self.chapter}.{self.fig_no}"
        else:
            self.tab_no += 1
            label = f"Table {self.chapter}.{self.tab_no}"
        p = self.doc.add_paragraph(style="Caption")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        # SEQ field lets Word build the List of Figures / Tables
        r = p.add_run(f"{kind} {self.chapter}.")
        _field(p, f"SEQ {kind} \\* ARABIC \\s 1", str(self.fig_no if kind == 'Figure' else self.tab_no))
        p.add_run(f": {text}")
        if kind == "Table":
            p.paragraph_format.keep_with_next = True
        return label

    def figure(self, path, caption, width_cm=15.5):
        path = Path(path)
        if not path.exists():
            self.para(f"[Missing figure: {path.name}]", italic=True)
            return self.caption("Figure", caption)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        return self.caption("Figure", caption)

    def table(self, headers, rows, caption=None, widths=None, size=9.5, header_fill="0D47A1"):
        label = self.caption("Table", caption) if caption else None
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = t.rows[0]
        _repeat_header(hdr)
        for i, h in enumerate(headers):
            c = hdr.cells[i]
            c.text = ""
            r = c.paragraphs[0].add_run(str(h))
            r.bold = True
            r.font.size = Pt(size)
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            _shade(c, header_fill)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                para = cells[i].paragraphs[0]
                para.paragraph_format.space_after = Pt(0)
                para.paragraph_format.line_spacing = 1.0
                self._rich(para, "" if v is None else str(v), size=size)
                if ri % 2 == 1:
                    _shade(cells[i], "EEF3FB")
        if widths:
            for row in t.rows:
                for i, w in enumerate(widths):
                    row.cells[i].width = Cm(w)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)
        return label

    def toc(self, title="Table of Contents", instruction='TOC \\o "1-3" \\h \\z \\u'):
        self.unnumbered_heading(title, new_page=True, toc=False)
        p = self.doc.add_paragraph()
        _field(p, instruction, "Right-click here and choose 'Update Field' to build this list.")

    def save(self, path):
        self.doc.save(str(path))
