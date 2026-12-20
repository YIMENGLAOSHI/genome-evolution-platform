#!/usr/bin/env python3
"""将 docs/paper_methodological_audit.md 转成可投稿 docx（A4、中文字体、图表编号、参考文献）。"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
MD_FILE = ROOT / "docs" / "paper_methodological_audit.md"
OUTPUT = ROOT / "docs" / "跨物种可追踪性证据审计_投稿版.docx"

FONT_CN = "宋体"
FONT_EN = "Times New Roman"


def set_cn_font(run, size: int | None = None, bold: bool = False):
    run.font.name = FONT_EN
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_CN)
    run.font.bold = bold
    if size:
        run.font.size = Pt(size)


def setup_page(doc: Document):
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)


def add_title(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    set_cn_font(run, 18, True)


def add_heading(doc: Document, text: str, level: int):
    num = {1: 16, 2: 14, 3: 13}.get(level, 12)
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_cn_font(run, num, True)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)


def add_para(doc: Document, text: str):
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_cn_font(run, 11)
    p.paragraph_format.first_line_indent = Cm(0.75)
    p.paragraph_format.line_spacing = 1.5


def add_table(doc: Document, header: list, rows: list[list]):
    # 标题行（表 1 XXX）
    num = len(doc.tables) + 1
    caption = doc.add_paragraph()
    run = caption.add_run(f"表 {num}  {header[0] if header else ''}")
    set_cn_font(run, 10, True)
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER

    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.style = "Table Grid"
    # 表头
    for i, h in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        set_cn_font(run, 10, True)
    # 数据行
    for ri, row in enumerate(rows, 1):
        for ci, val in enumerate(row):
            cell = table.rows[ri].cells[ci]
            cell.text = ""
            run = cell.paragraphs[0].add_run(str(val))
            set_cn_font(run, 10)
    # 编号（返回给调用方看表号）
    return num


def parse_table(lines: list[str]) -> tuple[list, list[list]] | None:
    """从 markdown table 行解析 (header, rows)。自动补列。"""
    data_lines = [l.strip() for l in lines if "---" not in l]
    if len(data_lines) < 2:
        return None
    header = [c.strip() for c in data_lines[0].strip("|").split("|")]
    rows = []
    max_cols = len(header)
    for l in data_lines[1:]:
        cells = [c.strip() for c in l.strip("|").split("|")]
        # 补列
        while len(cells) < max_cols:
            cells.append("")
        rows.append(cells[:max_cols])
    return header, rows


def main():
    md_text = MD_FILE.read_text(encoding="utf-8")
    lines = md_text.splitlines()

    doc = Document()
    setup_page(doc)

    # 状态机
    state = "init"
    table_lines = []

    # 跳过 YAML front matter
    if lines[0].strip() == "---":
        for i, l in enumerate(lines[1:], 1):
            if l.strip() == "---":
                lines = lines[i + 1 :]
                break

    for raw in lines:
        line = raw.rstrip()

        # Markdown 表
        if line.startswith("|") and not line.startswith("| #"):
            table_lines.append(line)
            state = "table"
            continue
        elif state == "table":
            if table_lines:
                result = parse_table(table_lines)
                if result:
                    add_table(doc, result[0], result[1])
                table_lines = []
                state = "normal"

        if not line.strip():
            continue

        # 标题层级
        if line.startswith("# "):
            add_title(doc, line[2:].strip())
        elif line.startswith("## "):
            add_heading(doc, line[3:].strip(), 1)
        elif line.startswith("### "):
            add_heading(doc, line[4:].strip(), 2)
        elif line.startswith("#### "):
            add_heading(doc, line[5:].strip(), 3)
        elif line.startswith("```"):
            continue  # 跳过代码块
        elif line.startswith("> "):
            # 引用块
            p = doc.add_paragraph()
            run = p.add_run(line[2:].strip())
            set_cn_font(run, 10, False)
            p.paragraph_format.left_indent = Cm(1)
        elif line.startswith("- ") or line.startswith("* "):
            p = doc.add_paragraph()
            run = p.add_run("• " + line[2:].strip())
            set_cn_font(run, 11)
        elif re.match(r"^\d+\. ", line):
            p = doc.add_paragraph()
            run = p.add_run(line.strip())
            set_cn_font(run, 11)
        else:
            # 正文段落
            if line.startswith("**") and line.endswith("**"):
                # 粗体独立行 → 小标题
                p = doc.add_paragraph()
                run = p.add_run(line.strip("*"))
                set_cn_font(run, 12, True)
            else:
                add_para(doc, line.strip())

    # 收尾
    if table_lines:
        result = parse_table(table_lines)
        if result:
            add_table(doc, result[0], result[1])

    doc.save(str(OUTPUT))
    print(f"✅ WROTE: {OUTPUT}")
    print(f"   路径: {OUTPUT}")
    print(f"   大小: {OUTPUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
