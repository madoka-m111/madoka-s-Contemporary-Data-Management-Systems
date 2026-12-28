"""生成实验报告 DOCX 的排版工具：字体、标题、表格、代码块、图注、页码。"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SONG = "宋体"
HEI = "黑体"
KAI = "楷体"
MONO = "Consolas"

MAX_TEXT_WIDTH_CM = 15.6  # A4 21cm - 左 2.8 - 右 2.5 再留一点余量
MAX_FIGURE_WIDTH_CM = 15.0

BLACK = RGBColor(0x1B, 0x1B, 0x1B)
GREY = RGBColor(0x59, 0x59, 0x59)
DARK = RGBColor(0x33, 0x33, 0x33)


class Report:
    """封装一份中文实验报告的常用排版动作。"""

    def __init__(self) -> None:
        self.doc = Document()
        self.figure_no = 0
        self.table_no = 0
        self._setup_page()
        self._setup_styles()

    # ------------------------------------------------------------------ 基础
    def _setup_page(self) -> None:
        section = self.doc.sections[0]
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.3)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.8)
        section.right_margin = Cm(2.5)
        section.header_distance = Cm(1.2)
        section.footer_distance = Cm(1.2)
        # 封面不显示页眉页脚
        section.different_first_page_header_footer = True

    def _setup_styles(self) -> None:
        normal = self.doc.styles["Normal"]
        normal.font.name = "Times New Roman"
        normal.font.size = Pt(10)
        normal.font.color.rgb = BLACK
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)
        pf = normal.paragraph_format
        pf.line_spacing = 1.2
        pf.space_before = Pt(0)
        pf.space_after = Pt(1.5)

        for name, size, before, after in (
            ("Heading 1", 13, 10, 5),
            ("Heading 2", 11.5, 8, 3),
            ("Heading 3", 10, 6, 3),
        ):
            style = self.doc.styles[name]
            style.font.name = "Times New Roman"
            style.font.size = Pt(size)
            style.font.bold = True
            style.font.color.rgb = BLACK
            style.element.rPr.rFonts.set(qn("w:eastAsia"), HEI)
            style.paragraph_format.space_before = Pt(before)
            style.paragraph_format.space_after = Pt(after)
            style.paragraph_format.line_spacing = 1.3
            style.paragraph_format.keep_with_next = True

        for name in ("List Bullet", "List Number"):
            style = self.doc.styles[name]
            style.font.name = "Times New Roman"
            style.font.size = Pt(10)
            style.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)
            style.paragraph_format.line_spacing = 1.2
            style.paragraph_format.space_after = Pt(2)

    # ------------------------------------------------------------------ 文字
    @staticmethod
    def set_font(run, size=10, bold=False, cn=SONG, en="Times New Roman",
                 color=None, italic=False) -> None:
        run.font.name = en
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        if color is not None:
            run.font.color.rgb = color
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.append(rFonts)
        rFonts.set(qn("w:ascii"), en)
        rFonts.set(qn("w:hAnsi"), en)
        rFonts.set(qn("w:eastAsia"), cn)

    def title(self, text: str, size: int = 22, space_before: int = 0,
              space_after: int = 12) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.3
        run = p.add_run(text)
        self.set_font(run, size=size, bold=True, cn=HEI, color=BLACK)

    def subtitle(self, text: str, size: int = 14) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)
        run = p.add_run(text)
        self.set_font(run, size=size, bold=False, cn=KAI, color=DARK)

    def h1(self, text: str) -> None:
        self.doc.add_heading(text, level=1)

    def h2(self, text: str) -> None:
        self.doc.add_heading(text, level=2)

    def h3(self, text: str) -> None:
        self.doc.add_heading(text, level=3)

    def para(self, text: str, indent: bool = True, size: int = 10,
             space_after: int = 2, align=None, bold: bool = False,
             cn=SONG, color=None) -> None:
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(space_after)
        if indent:
            pf.first_line_indent = Pt(size * 2)
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == "right":
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        run = p.add_run(text)
        self.set_font(run, size=size, bold=bold, cn=cn, color=color)

    def bullets(self, items: list[str], size: int = 10) -> None:
        for item in items:
            p = self.doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.left_indent = Cm(0.9)
            run = p.add_run(item)
            self.set_font(run, size=size)

    def numbered(self, items: list[str], size: int = 10) -> None:
        for index, item in enumerate(items, start=1):
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.9)
            pf.first_line_indent = Cm(-0.55)
            pf.space_after = Pt(2)
            run = p.add_run(f"（{index}）{item}")
            self.set_font(run, size=size)

    # ------------------------------------------------------------ 图表
    def caption(self, text: str, kind: str = "table") -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4 if kind == "table" else 2)
        p.paragraph_format.space_after = Pt(2 if kind == "table" else 6)
        p.paragraph_format.keep_with_next = kind == "table"
        run = p.add_run(text)
        self.set_font(run, size=8.5, bold=True, cn=HEI, color=DARK)

    def table_caption(self, text: str) -> str:
        self.table_no += 1
        label = f"表 {self.table_no}　{text}"
        self.caption(label, "table")
        return label

    def figure(self, image_path: str | Path, width_cm: float, text: str) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        width = min(width_cm, MAX_FIGURE_WIDTH_CM)
        p.add_run().add_picture(str(image_path), width=Cm(width))
        self.figure_no += 1
        self.caption(f"图 {self.figure_no}　{text}", "figure")

    @staticmethod
    def _shade(cell, fill: str) -> None:
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        tcPr.append(shd)

    @staticmethod
    def _cell_margins(table, top=20, bottom=20, left=65, right=65) -> None:
        tblPr = table._tbl.tblPr
        mar = OxmlElement("w:tblCellMar")
        for tag, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
            node = OxmlElement(f"w:{tag}")
            node.set(qn("w:w"), str(value))
            node.set(qn("w:type"), "dxa")
            mar.append(node)
        tblPr.append(mar)

    def table(self, headers: list[str], rows: list[list], widths: list[float] | None = None,
              font_size: float = 8.0, header_fill: str = "EDEDED",
              center_cols: tuple[int, ...] = (), first_col_bold: bool = False,
              caption: str | None = None) -> None:
        if caption:
            self.table_caption(caption)

        table = self.doc.add_table(rows=1, cols=len(headers))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        self._cell_margins(table)

        hdr = table.rows[0].cells
        for i, head in enumerate(headers):
            cell = hdr[i]
            self._shade(cell, header_fill)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            run = p.add_run(head)
            self.set_font(run, size=font_size, bold=True, cn=HEI, color=DARK)

        for values in rows:
            cells = table.add_row().cells
            for i, value in enumerate(values):
                cell = cells[i]
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.15
                if i in center_cols:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                run = p.add_run("" if value is None else str(value))
                self.set_font(run, size=font_size,
                              bold=(first_col_bold and i == 0), color=DARK)

        if widths:
            total = sum(widths)
            if total > MAX_TEXT_WIDTH_CM:
                widths = [w * MAX_TEXT_WIDTH_CM / total for w in widths]
            for row in table.rows:
                for i, width in enumerate(widths):
                    row.cells[i].width = Cm(width)

        # 表头跨页重复 + 行内不跨页断开
        for index, row in enumerate(table.rows):
            trPr = row._tr.get_or_add_trPr()
            cant_split = OxmlElement("w:cantSplit")
            trPr.append(cant_split)
            if index == 0:
                tblHeader = OxmlElement("w:tblHeader")
                tblHeader.set(qn("w:val"), "true")
                trPr.append(tblHeader)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(4)
        spacer.paragraph_format.line_spacing = 1.0

    def code(self, text: str, size: float = 7.5) -> None:
        lines = text.strip("\n").split("\n")
        for line in lines:
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.6)
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing = 1.0
            run = p.add_run(line if line else " ")
            self.set_font(run, size=size, cn=SONG, en=MONO, color=DARK)
            pPr = p._p.get_or_add_pPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear")
            shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), "F6F6F6")
            pPr.append(shd)
        tail = self.doc.add_paragraph()
        tail.paragraph_format.space_after = Pt(4)
        tail.paragraph_format.line_spacing = 1.0

    def note(self, text: str) -> None:
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.left_indent = Cm(0.6)
        run = p.add_run(text)
        self.set_font(run, size=10, cn=KAI, color=GREY)

    def page_break(self) -> None:
        self.doc.add_page_break()

    # ------------------------------------------------------------ 页眉页脚
    def header(self, text: str) -> None:
        header = self.doc.sections[0].header
        p = header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(text)
        self.set_font(run, size=9, color=GREY)
        pPr = p._p.get_or_add_pPr()
        borders = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "BFBFBF")
        borders.append(bottom)
        pPr.append(borders)

    def footer_with_page(self) -> None:
        footer = self.doc.sections[0].footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("第 ")
        self.set_font(run, size=9, color=GREY)

        run_page = p.add_run()
        self.set_font(run_page, size=9, color=GREY)
        fld_begin = OxmlElement("w:fldChar")
        fld_begin.set(qn("w:fldCharType"), "begin")
        instr = OxmlElement("w:instrText")
        instr.set(qn("xml:space"), "preserve")
        instr.text = " PAGE "
        fld_end = OxmlElement("w:fldChar")
        fld_end.set(qn("w:fldCharType"), "end")
        run_page._r.append(fld_begin)
        run_page._r.append(instr)
        run_page._r.append(fld_end)

        run_tail = p.add_run(" 页")
        self.set_font(run_tail, size=9, color=GREY)

    def save(self, path: str | Path) -> None:
        self.doc.save(str(path))
