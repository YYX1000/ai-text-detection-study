"""生成 Word 实验报告：report/ai-text-detection-study_report.docx（按论文格式排版）

内容结构（全部从仓库内真实数据/源码读取，重新运行即可同步更新）：
  1. 概述与方法口径（样本库、检测器、评估口径）
  2. 实验脚本（脚本清单、复现命令、核心实现片段）
  3. 对照测试数据（基础检测、切片、误报案例、Unicode 规避矩阵、水印衰减、文献对照）
  4. 对比图表（6 张真实图表 + 图注与解读）
  5. 风险与伦理分析报告（report/ethics_report.md 全文渲染）
  6. 参考文献（references.bib 16 条，带编号）
  附录：门禁状态、替代方案与残余风险、数据/脚本索引

论文格式：作业名称=小三黑体；目录=小四宋体、固定行距 20 磅、三级目录（Word TOC 域）；一级标题=四号黑体/段前段后 0.5 行、二级=小四宋体加粗、三级=五号宋体加粗（首行缩进 2 字符）；正文=五号宋体、单倍行距、首行缩进 2 字符；英文/数字=Times New Roman；图表标题=居中五号宋体。
依赖：python-docx（pip install python-docx），纯标准库解析数据。
用法：python3 tools/build_report_docx.py [--output report/ai-text-detection-study_report.docx]
"""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures" / "out"

BODY_FONT_CN = "宋体"
HEAD_FONT_CN = "黑体"
CODE_FONT = "Consolas"
FONT_EN = "Times New Roman"
# 论文字号：小三=15pt，四号=14pt，小四=12pt，五号=10.5pt
SZ_XIAOSAN = 15
SZ_SIHAO = 14
SZ_XIAOSI = 12
SZ_WUHAO = 10.5
DARK_BLUE = RGBColor(0x1F, 0x3A, 0x5F)
GRAY = RGBColor(0x59, 0x59, 0x59)
RED = RGBColor(0xB0, 0x2A, 0x2A)


# --------------------------------------------------------------------------- 基础样式工具

def set_cn_font(run_or_style, font_cn, font_en=None):
    rpr = run_or_style.element.get_or_add_rPr() if hasattr(run_or_style, "element") else None
    if hasattr(run_or_style, "font"):
        run_or_style.font.name = font_en or font_cn
        rpr = run_or_style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font_cn)
    rfonts.set(qn("w:ascii"), font_en or font_cn)
    rfonts.set(qn("w:hAnsi"), font_en or font_cn)


def shade(cell_or_par, hex_fill):
    el = cell_or_par._tc if hasattr(cell_or_par, "_tc") else cell_or_par._p
    pr = el.get_or_add_tcPr() if hasattr(el, "get_or_add_tcPr") else el.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pr.append(shd)


def add_page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("ai-text-detection-study · 第 ")
    r.font.size = Pt(8); r.font.color.rgb = GRAY
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)
    r2 = p.add_run(" 页")
    r2.font.size = Pt(8); r2.font.color.rgb = GRAY


def add_header_text(section, text):
    p = section.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run(text)
    r.font.size = Pt(8); r.font.color.rgb = GRAY


def _set_style_fonts(style, east_asia, ascii_font=FONT_EN):
    """样式字体：西文 Times New Roman，中文 east_asia。"""
    style.font.name = ascii_font
    rPr = style.element.get_or_add_rPr()
    rfonts = rPr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts"); rPr.append(rfonts)
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:cs"), ascii_font)
    rfonts.set(qn("w:eastAsia"), east_asia)


def _set_chars_first_line_indent(p, chars=200, font_pt=10.5):
    """首行缩进 2 字符：同时写 w:firstLineChars（中文字符数×100）与 w:firstLine（缇）。"""
    p.paragraph_format.first_line_indent = Pt(font_pt * 2)
    ind = p._p.get_or_add_pPr().find(qn("w:ind"))
    if ind is not None:
        ind.set(qn("w:firstLineChars"), str(chars))


def _configure_heading(h, east_asia, size_pt, bold, before_lines, after_lines, first_line=False):
    """论文格式标题：左对齐、单倍行距、段前段后以「行」为单位设定。"""
    _set_style_fonts(h, east_asia, FONT_EN)
    h.font.size = Pt(size_pt); h.font.bold = bold
    h.font.color.rgb = RGBColor(0, 0, 0)
    pf = h.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.line_spacing = 1.0
    before_pt = 0.5 * size_pt if before_lines else 0.0
    after_pt = 0.5 * size_pt if after_lines else 0.0
    pf.space_before = Pt(before_pt); pf.space_after = Pt(after_pt)
    sp = h.element.get_or_add_pPr().find(qn("w:spacing"))
    if sp is not None:  # 段前/段后 0.5 行（Word 的 *Lines 属性，百分之一行）
        sp.set(qn("w:beforeLines"), str(before_lines))
        sp.set(qn("w:afterLines"), str(after_lines))
    if first_line:
        if h.element.get_or_add_pPr().find(qn("w:ind")) is None:
            h.paragraph_format.first_line_indent = Pt(size_pt * 2)
        ind = h.element.get_or_add_pPr().find(qn("w:ind"))
        if ind is not None:
            ind.set(qn("w:firstLineChars"), "200")


def add_toc_field(doc, levels="1-3"):
    r"""插入 Word 三级目录域（TOC \o "1-3"），打开文档时由 Word 自动更新。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(20)  # 固定行距 20 磅
    run = p.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin"); b.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
    instr.text = f' TOC \\o "{levels}" \\h \\z \\u '
    sep = OxmlElement("w:fldChar"); sep.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t")
    t.text = "（目录域：打开文档后若未自动生成，请在此处右键 → 更新域 / Update Field 生成三级目录）"
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    for el in (b, instr, sep, t, e):
        run._r.append(el)
    return p


def _enable_update_fields(doc):
    settings = doc.settings.element
    uf = settings.find(qn("w:updateFields"))
    if uf is None:
        uf = OxmlElement("w:updateFields"); settings.append(uf)
    uf.set(qn("w:val"), "true")


def setup_styles(doc):
    """按论文格式设置样式：
    一级标题=中文四号黑体，二级=小四宋体加粗，三级=五号宋体加粗（首行缩进2字符）；
    正文=五号宋体，单倍行距；目录=小四宋体、固定行距 20 磅（三级）。英文一律 Times New Roman。"""
    normal = doc.styles["Normal"]
    normal.font.size = Pt(SZ_WUHAO)
    _set_style_fonts(normal, BODY_FONT_CN, FONT_EN)
    npf = normal.paragraph_format
    npf.space_before = Pt(0); npf.space_after = Pt(0)
    npf.line_spacing = 1.0
    npf.alignment = WD_ALIGN_PARAGRAPH.LEFT

    _configure_heading(doc.styles["Heading 1"], HEAD_FONT_CN, SZ_SIHAO, bold=False,
                       before_lines=50, after_lines=50, first_line=False)
    _configure_heading(doc.styles["Heading 2"], BODY_FONT_CN, SZ_XIAOSI, bold=True,
                       before_lines=0, after_lines=0, first_line=False)
    _configure_heading(doc.styles["Heading 3"], BODY_FONT_CN, SZ_WUHAO, bold=True,
                       before_lines=0, after_lines=0, first_line=True)

    # 目录条目：小四宋体，行距固定 20 磅，三级
    for lvl, indent_cm in ((1, 0.0), (2, 0.5), (3, 1.0)):
        name = f"TOC {lvl}"
        try:
            st = doc.styles[name]
        except KeyError:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = doc.styles["Normal"]
        _set_style_fonts(st, BODY_FONT_CN, FONT_EN)
        st.font.size = Pt(SZ_XIAOSI); st.font.bold = False; st.font.color.rgb = RGBColor(0, 0, 0)
        pf = st.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(20)
        pf.space_before = Pt(0); pf.space_after = Pt(0)
        pf.left_indent = Cm(indent_cm)


# --------------------------------------------------------------------------- 段落 / 表格 / 图片 / 代码

def para(doc, text="", bold=False, italic=False, size=None, color=None, align=None,
         style=None, space_after=None, indent=True):
    """正文段落：五号宋体（英文 Times New Roman）、单倍行距、首行缩进 2 字符（indent=False 可关闭）。"""
    p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.line_spacing = 1.0
    if indent:
        _set_chars_first_line_indent(p, 200, SZ_WUHAO)
    if text:
        add_rich_runs(p, text, base_bold=bold, base_italic=italic, size=size, color=color)
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    return p


def add_rich_runs(p, text, base_bold=False, base_italic=False, size=None, color=None):
    """支持 **粗体**、`代码` 行内标记。"""
    tokens = re.split(r"(\*\*.+?\*\*|`[^`]+`)", text)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            r = p.add_run(tok[2:-2]); r.bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1]); r.font.name = CODE_FONT
            set_cn_font(r, BODY_FONT_CN, CODE_FONT)
            r.font.size = Pt((size or 10.5) - 1)
            shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "F2F2F2")
            r._r.get_or_add_rPr().append(shd)
            continue
        else:
            r = p.add_run(tok); r.bold = base_bold
        r.italic = base_italic
        if size: r.font.size = Pt(size)
        if color: r.font.color.rgb = color


def bullet(doc, text, level=0, size=None):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    add_rich_runs(p, text, size=size)
    p.paragraph_format.space_after = Pt(2)
    return p


def numbered(doc, idx, text, size=None):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.75)
    p.paragraph_format.first_line_indent = Cm(-0.6)
    r = p.add_run(f"{idx}. ")
    add_rich_runs(p, text, size=size)
    p.paragraph_format.space_after = Pt(2)
    return p


def code_block(doc, text, size=8.2):
    for line in text.rstrip("\n").split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.left_indent = Cm(0.3)
        r = p.add_run(line if line else " ")
        r.font.name = CODE_FONT
        set_cn_font(r, BODY_FONT_CN, CODE_FONT)
        r.font.size = Pt(size)
        shade(p, "F4F5F7")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def table(doc, header, rows, widths=None, font_size=8.5, header_fill="1F3A5F", align_center=False):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        c = t.cell(0, j)
        c.text = ""
        r = c.paragraphs[0].add_run(str(h))
        r.bold = True; r.font.size = Pt(font_size); r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cn_font(r, HEAD_FONT_CN)
        shade(c, header_fill)
    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.text = ""
            p = c.paragraphs[0]
            if align_center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_rich_runs(p, str(val), size=font_size)
            if i % 2 == 0:
                shade(c, "F2F5F9")
    if widths:
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def caption(doc, text):
    """图表标题：居中、五号宋体（英文 Times New Roman）、不缩进。"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.bold = False; r.italic = False
    r.font.size = Pt(SZ_WUHAO); r.font.color.rgb = RGBColor(0, 0, 0)
    set_cn_font(r, BODY_FONT_CN, FONT_EN)
    return p


def figure(doc, path, cap, width_in=6.1):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width_in))
    p.paragraph_format.space_after = Pt(2)
    caption(doc, cap)


def callout(doc, title, text, fill="FFF4E5"):
    t = doc.add_table(rows=1, cols=1); t.style = "Table Grid"
    c = t.cell(0, 0); shade(c, fill)
    c.text = ""
    p = c.paragraphs[0]
    r = p.add_run(title + "  "); r.bold = True; r.font.color.rgb = RED
    add_rich_runs(p, text, size=9.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# --------------------------------------------------------------------------- 数据读取

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def read_csv(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def auroc(pairs):
    pos = [s for s, l in pairs if l == 1]; neg = [s for s, l in pairs if l == 0]
    if not pos or not neg:
        return float("nan")
    ranked = sorted(pairs, key=lambda x: x[0]); ranks = [0.0] * len(ranked); i = 0
    while i < len(ranked):
        j = i
        while j + 1 < len(ranked) and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        ar = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[k] = ar
        i = j + 1
    rp = sum(r for r, (_, l) in zip(ranks, ranked) if l == 1)
    n1, n0 = len(pos), len(neg)
    return (rp - n1 * (n1 + 1) / 2) / (n1 * n0)


def compute_all():
    d = {}
    d["test"] = read_jsonl(ROOT / "data/samples.jsonl")
    d["cal"] = read_jsonl(ROOT / "data/calibration.jsonl")
    d["basic"] = read_csv(ROOT / "data/results_basic.csv")
    d["cal_res"] = read_csv(ROOT / "data/results_calibration.csv")
    d["evaded"] = read_csv(ROOT / "data/results_evaded.csv")
    d["metrics"] = read_csv(ROOT / "data/metrics.csv")
    d["thr"] = json.loads((ROOT / "data/thresholds.json").read_text(encoding="utf-8"))
    d["fp"] = read_csv(ROOT / "data/false_positive_cases.csv")
    d["wm"] = read_csv(ROOT / "data/watermark_decay.csv")
    d["dets"] = ["hc3", "gltr_lite", "fast_detect_gpt", "ppl_baseline", "mage", "openai", "radar", "binoculars_lite"]
    d["by"] = defaultdict(list)
    for r in d["basic"]:
        if r["score"] not in ("", "nan"):
            d["by"][r["detector"]].append(r)
    overall = {r["detector"]: r for r in d["metrics"] if r["slice"] == "overall"}
    d["overall"] = overall
    # confusion at threshold
    d["conf"] = {}
    for det, rs in d["by"].items():
        t = d["thr"][det]["threshold"]
        hum = [r for r in rs if r["label"] == "0"]; ai = [r for r in rs if r["label"] == "1"]
        fp = sum(1 for r in hum if float(r["score"]) > t)
        tp = sum(1 for r in ai if float(r["score"]) > t)
        d["conf"][det] = dict(fp=fp, n_h=len(hum), tp=tp, n_a=len(ai))
    # evasion matrix
    base_pairs = {det: [(float(r["score"]), int(r["label"])) for r in rs] for det, rs in d["by"].items()}
    ev = defaultdict(list)
    for r in d["evaded"]:
        if r["score"] not in ("", "nan"):
            ev[(r["detector"], r["strength"])].append((float(r["score"]), int(r["label"])))
    d["evasion"] = {}
    for det in d["dets"]:
        humans = [p for p in base_pairs[det] if p[1] == 0]
        row = {"base": auroc(base_pairs[det])}
        t = d["thr"][det]["threshold"]
        for s in ("light", "medium", "heavy"):
            pairs = ev[(det, s)]
            row[s] = auroc(pairs + humans)
            row[s + "_tpr"] = sum(1 for sc, l in pairs if sc > t) / len(pairs) if pairs else float("nan")
        d["evasion"][det] = row
    return d


# --------------------------------------------------------------------------- Markdown → docx（用于 ethics_report.md 与文献表）

def parse_md_table(lines, start):
    rows = []
    i = start
    while i < len(lines) and lines[i].strip().startswith("|"):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            rows.append(cells)
        i += 1
    return rows, i


def render_markdown(doc, md_text, base_heading=1, table_font=8.5):
    lines = md_text.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            i += 1; continue
        if s.startswith("```"):
            j = i + 1; buf = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(lines[j]); j += 1
            code_block(doc, "\n".join(buf))
            i = j + 1; continue
        if s.startswith("|"):
            rows, j = parse_md_table(lines, i)
            if rows:
                table(doc, rows[0], rows[1:], font_size=table_font)
            i = j; continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lvl = max(1, min(3, len(m.group(1)) - 1 + base_heading))
            h = doc.add_heading(level=lvl)
            add_rich_runs(h, m.group(2))
            i += 1; continue
        if s.startswith(">"):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.5)
            add_rich_runs(p, s.lstrip("> ").strip(), base_italic=True, size=9.5, color=GRAY)
            i += 1; continue
        if s.startswith("- "):
            bullet(doc, s[2:].strip()); i += 1; continue
        m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m:
            numbered(doc, m.group(1), m.group(2)); i += 1; continue
        para(doc, s)
        i += 1


# --------------------------------------------------------------------------- BibTeX

def parse_bib(path):
    text = path.read_text(encoding="utf-8")
    entries = []
    for m in re.finditer(r"@(\w+)\{([^,]+),\s*\n(.*?)\n\}", text, re.S):
        etype, key, body = m.group(1), m.group(2).strip(), m.group(3)
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*\{(.*?)\},?\s*$", body, re.M):
            fields[fm.group(1).lower()] = fm.group(2).strip()
        entries.append((etype, key, fields))
    return entries


def format_authors(a):
    names = [n.strip() for n in a.split(" and ")]
    out = []
    etal = False
    for n in names:
        if n == "others":
            etal = True; continue
        if "," in n:
            last, first = [x.strip() for x in n.split(",", 1)]
            initial = " ".join(p[0] + "." for p in first.split() if p)
            out.append(f"{last}, {initial}".strip().rstrip(","))
        else:
            out.append(n)
    if len(out) > 6:
        out = out[:6]; etal = True
    s = "; ".join(out)
    if etal:
        s += ", et al." if s else "et al."
    return s


def format_reference(etype, fields):
    parts = []
    if "author" in fields:
        parts.append(format_authors(fields["author"]))
    if "title" in fields:
        parts.append(fields["title"])
    venue = fields.get("booktitle") or fields.get("journal") or ""
    if venue:
        vol = fields.get("volume", ""); num = fields.get("number", ""); pages = fields.get("pages", "")
        v = venue
        if vol:
            v += f", {vol}" + (f"({num})" if num else "") + (f": {pages.replace('--', '–')}" if pages else "")
        parts.append(v)
    if "year" in fields:
        parts.append(fields["year"])
    if "doi" in fields:
        parts.append(f"doi:{fields['doi']}")
    return ". ".join(parts) + "."


# --------------------------------------------------------------------------- 源码片段提取

def extract_source(rel_path, start_marker, end_marker=None, max_lines=60):
    text = (ROOT / rel_path).read_text(encoding="utf-8")
    i = text.find(start_marker)
    if i < 0:
        return f"# 未找到片段: {start_marker}"
    if end_marker:
        j = text.find(end_marker, i + len(start_marker))
        seg = text[i:j if j > 0 else i + 4000]
    else:
        # 按缩进截取到下一个同级 def
        lines = text[i:].split("\n")
        indent = len(lines[0]) - len(lines[0].lstrip())
        seg_lines = [lines[0]]
        for ln in lines[1:]:
            if re.match(rf"^\s{{0,{indent}}}(def |class |if __name__)", ln) and ln.strip():
                break
            seg_lines.append(ln)
        seg = "\n".join(seg_lines)
    seg = seg.rstrip("\n").split("\n")[:max_lines]
    return "\n".join(seg).rstrip()


# --------------------------------------------------------------------------- 主构建

def build(out_path):
    d = compute_all()
    doc = Document()
    setup_styles(doc)
    sec = doc.sections[0]
    sec.page_height = Cm(29.7); sec.page_width = Cm(21.0)   # A4
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    add_header_text(sec, "ai-text-detection-study · 实验报告 · 2026-12-29")
    add_page_number_footer(sec)

    # ======================= 作业名称（小三黑体）+ 核心结论 + 目录（三级目录，小四宋体、固定行距 20 磅）
    title_p = doc.add_paragraph(); title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(6); title_p.paragraph_format.space_after = Pt(8)
    title_p.paragraph_format.line_spacing = 1.0
    r = title_p.add_run("开源文本 AI 检测与「去 AI 味」规避对照实验")
    r.bold = True; r.font.size = Pt(SZ_XIAOSAN); r.font.color.rgb = RGBColor(0, 0, 0)
    set_cn_font(r, HEAD_FONT_CN, FONT_EN)   # 小三黑体
    sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(2); sub.paragraph_format.line_spacing = 1.0
    r = sub.add_run("实验报告：实验脚本 · 对照测试数据 · 对比图表 · 风险与伦理分析 · 参考文献")
    r.font.size = Pt(SZ_WUHAO); set_cn_font(r, BODY_FONT_CN, FONT_EN)
    meta = doc.add_paragraph(); meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.paragraph_format.space_after = Pt(8); meta.paragraph_format.line_spacing = 1.0
    r = meta.add_run("仓库：https://github.com/YYX1000/ai-text-detection-study    日期：2026-12-29")
    r.font.size = Pt(SZ_WUHAO); set_cn_font(r, BODY_FONT_CN, FONT_EN)
    para(doc, "**核心结论**：检测结果只能作为启动进一步核查的线索，**不能直接认定作弊**。任何检测器分数都只是弱信号，"
              "必须进入五级证据链研判流程（report/judgment_workflow.md）与伦理边界约束（report/ethics_report.md）。")
    para(doc, "代码许可为 MIT（见 LICENSE，数据/权重附加声明见 NOTICE）；HC3 抽样子集遵循 CC-BY-SA 及更严格源协议"
              "（见 data/SOURCES.md）；模型权重不随仓库分发，经 tools/download_models.py 下载并校验 SHA-256。")
    page_break(doc)

    # 目录：标题（四号黑体居中，非 Heading 样式，避免自身进入目录）+ 三级目录域
    # （目录条目为小四宋体、固定行距 20 磅；TOC 1/2/3 样式已在 setup_styles 定义）
    hp = doc.add_paragraph(); hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hp.paragraph_format.line_spacing = 1.0; hp.paragraph_format.space_after = Pt(6)
    r = hp.add_run("目　　录")
    r.bold = False; r.font.size = Pt(SZ_SIHAO); set_cn_font(r, HEAD_FONT_CN, FONT_EN)
    add_toc_field(doc, levels="1-3")
    page_break(doc)

    # ======================= 1 概述
    doc.add_heading("1  概述与方法口径", level=1)
    doc.add_heading("1.1 项目简介", level=2)
    para(doc, "本项目在统一管线下真实运行 8 个 AI 文本检测器（统计类 / 分类器 / 零样本曲率 / 代理模型），"
              "在 HC3 人机配对样本库上测量基础检测性能、误报分布，并以 Unicode 结构性扰动与水印混排攻击作为规避对照；"
              "同时调研 10 个开源检测器/水印方案，形成缺陷归因分析、教师端五级证据链研判流程、"
              "「去 AI 味」教学辅助 CLI 与风险伦理报告。无法在本机环境完成的项目均以明确标注的替代方案登记"
              "（report/substitutions.md），不伪造真实运行数据。")
    para(doc, "本报告由 tools/build_report_docx.py 从仓库内真实数据文件、源码与图表自动生成，"
              "所有数字均可回溯到 data/ 下对应的 CSV/JSONL 文件。")

    doc.add_heading("1.2 数据与样本库", level=2)
    all_rows = d["test"] + d["cal"]
    gen = Counter((r["genre"], r["model"]) for r in all_rows)
    genres = ["eli5_explanation", "finance_qa", "medicine_qa", "open_qa", "wiki_qa"]
    rows = []
    for g in genres:
        h = gen[(g, "human")]; a = gen[(g, "chatgpt-gpt-3.5")]
        rows.append([g, h, a, h + a])
    rows.append(["合计", sum(int(r[1]) for r in rows), sum(int(r[2]) for r in rows), len(all_rows)])
    table(doc, ["文体", "人类文本（条）", "ChatGPT-3.5 文本（条）", "合计（条）"], rows, font_size=9)
    caption(doc, "表 1-1  样本库构成（920 条 = 460 对，测试集 744 / 校准集 176；配对率 100%，按问题级 8:2 切分）")
    for line in [
        "来源：HC3 英文版（Hello-SimpleAI）同题「人类回答 vs ChatGPT-3.5 回答」天然配对；主体长度窗口 500–1200 字符，"
        "open_qa 为补足 G1-1 每文体 ≥50 对，用 `build_samples.py --augment-openqa` 放宽长度下限到 300 字符追加 44 对（原 16 → 60 对），原有 832 条 id 与切分保持不变。",
        "整体长度中位数：人类 708 字符 vs ChatGPT 982 字符，差异 27.9%（< 30% 门禁）。已知副作用：open_qa 内人类回答普遍短于 ChatGPT 回答，导致部分检测器出现短文本误报与长度偏科。",
        "数据诚实性：合成/模拟数据仅存放于 data/demo/ 并逐处标注，绝不冒充实验结果。",
    ]:
        bullet(doc, line)

    doc.add_heading("1.3 检测器清单与运行状态", level=2)
    det_info = [
        ("hc3", "分类器", "Hello-SimpleAI/chatgpt-detector-roberta（RoBERTa-base）", "全量真实运行", "域内同分布（HC3 微调）"),
        ("gltr_lite", "统计", "GPT-2 top-10/top-100 占比 + 平均对数概率 + 逻辑回归（校准集拟合）", "全量真实运行", "GLTR 降级自实现"),
        ("fast_detect_gpt", "零样本曲率", "按论文 arXiv:2310.05130 解析解自实现（GPT-2 采样=打分）", "全量真实运行", "非官方代码；GPT-2 对"),
        ("ppl_baseline", "统计", "GPT-2 平均对数概率", "全量真实运行", "最简统计基线"),
        ("mage", "分类器", "yaful/MAGE（Longformer）", "全量真实运行", "输入自动 pad 到 512 倍数"),
        ("openai", "分类器", "openai-community/roberta-base-openai-detector", "全量真实运行", "score = P(fake)"),
        ("radar", "分类器", "TrustSafeAI/RADAR-Vicuna-7B", "全量真实运行", "config 无 id2label，按官方 Space 下标 0=AI"),
        ("binoculars_lite", "代理（非官方）", "gpt2/distilgpt2 交叉困惑度比取负", "全量真实运行", "不可代表官方 Binoculars"),
        ("detectgpt_lite", "零样本曲率", "按论文 arXiv:2301.11305 自实现（GPT-2 + t5-small，k=20）", "仅冒烟（10 条 + 3 条白盒验证）", "黑盒失配方向反向"),
    ]
    table(doc, ["检测器", "类别", "实现 / 权重", "运行状态", "备注"], [list(x) for x in det_info], font_size=8)
    caption(doc, "表 1-2  检测器清单（权重不随仓库分发，经 tools/download_models.py 下载并校验 SHA-256）")

    doc.add_heading("1.4 评估与校准口径", level=2)
    for line in [
        "阈值：只来自校准集（176 条，88 人类 + 88 AI），按「校准集人类最高分 + 严格大于」取阈值（等价校准 FPR=0），测试集不参与任何调参；校准集较小，测试集实际 FPR 会略高于名义 1%。",
        "TPR@FPR=1%：指**校准阈值下**的召回率；由于校准人类仅 88 条，该指标对单个校准样本高度敏感，必须与 AUROC、阈值、校准样本量并列报告。",
        "AUROC：秩法计算，分数越高越判为 AI；规避实验的 AUROC 按 figures/fig_heatmap.py 约定，将规避后 AI 文本分数与基线人类分数合并计算。",
        "类别映射：模型字段非 human 的样本标为 label=1（AI），human 标为 label=0。",
    ]:
        bullet(doc, line)
    page_break(doc)

    # ======================= 2 实验脚本
    doc.add_heading("2  实验脚本", level=1)
    para(doc, "全部脚本位于仓库 src/、figures/、tools/，纯标准库实现的部分可离线运行；重依赖（torch/transformers）延迟加载，"
              "环境未安装时 demo 管线仍可运行（见 run_all.sh 离线自测链）。")
    doc.add_heading("2.1 脚本清单", level=2)
    scripts = [
        ("run_all.sh", "一键离线自测链：schema 校验 → 水印统计自测 → unicode 自测 → demo 检测/校准/评测（无需 torch）", "./run_all.sh"),
        ("src/build_samples.py", "从 HC3 原始数据构建 8:2 配对样本库；--validate 校验 schema/id/切分隔离；--augment-openqa 增量补充 open_qa", "python3 src/build_samples.py --validate / --augment-openqa"),
        ("src/run_detector.py", "统一检测接口：8 个全量适配器 + detectgpt_lite；逐条出分、失败显式记录、支持 --start/--end 分段与 --carry 透传", "python3 src/run_detector.py --detectors <列表> --input <jsonl> --output <csv>"),
        ("src/calibrate.py", "仅用校准集反推阈值（FPR=1%），保留 gltr_lite 逻辑回归权重", "python3 src/calibrate.py --results data/results_calibration.csv"),
        ("src/evaluate.py", "总体 + 文体/模型/长度切片指标（AUROC、TPR、P/R/F1）", "python3 src/evaluate.py --results data/results_basic.csv"),
        ("src/evaders/run_evaders.py", "批量规避：unicode 离线；prompt_rewrite / paraphrase / backtranslate / cross_model_rewrite 需 OPENAI_* 环境；语义过滤 SBERT≥0.7（缺依赖降级 difflib，unicode 豁免）", "python3 src/evaders/run_evaders.py --evaders unicode --input data/samples.jsonl --output data/evaded_pairs.jsonl"),
        ("src/evaders/unicode_perturb.py", "同形字 / 零宽字符 / 混合扰动（rate + seed 可复现），--self-test 自测", "python3 src/evaders/unicode_perturb.py --self-test"),
        ("src/evaders/backtranslate.py 等", "4 种 LLM 改写手段 + human_polish.md 人工润色操作规程（操作定义与 light/medium/heavy 强度参数）", "见文件头说明"),
        ("src/watermark/kirchenbauer.py", "绿/红表哈希水印：生成端 LogitsProcessor、检测端 z 分数；--self-test", "python3 src/watermark/kirchenbauer.py --self-test"),
        ("src/watermark/generate_samples.py / mix_attack.py", "GPT-2 水印文本真实生成；按占比混排（100/75/50/25%）并统计 TPR", "python3 src/watermark/mix_attack.py --samples data/watermark_samples.jsonl --humans data/calibration.jsonl"),
        ("src/watermark/run_watermark_experiment.py", "改写强度衰减实验（默认，需 transformers/API）与 --synthetic 管线模拟（输出 data/demo）", "python3 src/watermark/run_watermark_experiment.py --synthetic"),
        ("figures/fig_*.py（6 个）", "ROC 叠加、分数分布、指标柱状、削弱热力图、分组柱状、水印衰减；每图一脚本，参数可指定输入/输出", "for f in figures/fig_*.py; do python3 \"$f\"; done"),
        ("tools/download_models.py", "权重下载与校验：清单 models_manifest.json（7 模型 46 文件）；ModelScope 直连 / hf-mirror 分块并行 + 强制 SHA-256", "python3 tools/download_models.py --verify"),
        ("tools/deai_tool/deai.py", "「去 AI 味」写作教学 CLI：痕迹可视化 + gltr_lite 相似度 + 改写建议 + 固定 AI 使用声明（无依赖自动降级）", "python3 tools/deai_tool/deai.py --demo"),
        ("tools/build_report_docx.py", "生成本 Word 报告", "python3 tools/build_report_docx.py"),
    ]
    table(doc, ["脚本", "功能", "关键用法"], [list(x) for x in scripts], widths=[3.6, 7.6, 5.8], font_size=8)
    caption(doc, "表 2-1  实验脚本清单")

    doc.add_heading("2.2 复现命令", level=2)
    code_block(doc, """# ① 环境与离线自测链（无需 torch）
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_all.sh

# ② 权重（不随仓库分发，约 4 GB；清单 tools/models_manifest.json）
python3 tools/download_models.py --verify        # 逐文件 SHA-256 校验
python3 tools/download_models.py                 # 按需下载（ModelScope / hf-mirror 分块并行）
export OPENAI_DETECTOR_PATH=models/roberta-base-openai-detector
export HC3_DETECTOR_PATH=models/chatgpt-detector-roberta
export RADAR_DETECTOR_PATH=models/RADAR-Vicuna-7B
export MAGE_DETECTOR_PATH=models/MAGE
export GPT2_PATH=models/gpt2 GPT2_PERFORMER_PATH=models/distilgpt2 DETECTGPT_PERTURB_MODEL=models/t5-small

# ③ 基础检测（阈值只来自校准集）
DETS=openai,hc3,radar,mage,ppl_baseline,gltr_lite,fast_detect_gpt,binoculars_lite
python3 src/run_detector.py --detectors $DETS --calibration data/calibration.jsonl \\
    --input data/calibration.jsonl --output data/results_calibration.csv
python3 src/calibrate.py --results data/results_calibration.csv
python3 src/run_detector.py --detectors $DETS --calibration data/calibration.jsonl \\
    --input data/samples.jsonl --output data/results_basic.csv
python3 src/evaluate.py --results data/results_basic.csv

# ④ 规避与水印
python3 src/evaders/run_evaders.py --evaders unicode --input data/samples.jsonl --output data/evaded_pairs.jsonl
python3 src/run_detector.py --detectors $DETS --input data/evaded_pairs.jsonl --text-field new_text \\
    --carry evader,strength --output data/results_evaded.csv
python3 src/watermark/mix_attack.py --samples data/watermark_samples.jsonl --humans data/calibration.jsonl

# ⑤ 图表与教学工具
for f in figures/fig_*.py; do python3 "$f"; done
python3 tools/deai_tool/deai.py --demo""")

    doc.add_heading("2.3 核心实现片段", level=2)
    para(doc, "以下代码片段直接摘自仓库源码（生成报告时自动读取）。", size=9.5, color=GRAY)
    snippets = [
        ("（1）Unicode 同形字 / 零宽字符扰动 —— src/evaders/unicode_perturb.py",
         extract_source("src/evaders/unicode_perturb.py", "def perturb(", "def homoglyph_count(")),
        ("（2）Fast-DetectGPT 条件概率曲率（按论文 Algorithm 1 + Appendix B 解析解自实现）—— src/run_detector.py",
         extract_source("src/run_detector.py", "class FastDetectGPT(BaseDetector):", "class DetectGPTLite(BaseDetector):", max_lines=65)),
        ("（3）DetectGPT-lite（GPT-2 打分 + t5-small mask-filling 扰动）—— src/run_detector.py",
         extract_source("src/run_detector.py", "    def _perturb(self, words, rng):", "class GLTRLite(BaseDetector):", max_lines=45)),
        ("（4）Binoculars 简化版（代理模型，分数取负以对齐「越高越像 AI」）—— src/run_detector.py",
         extract_source("src/run_detector.py", "class BinocularsLite(BaseDetector):", "class FastDetectGPT(BaseDetector):", max_lines=35)),
        ("（5）阈值校准（仅用校准集，FPR≤fpr 取人类分数上分位）—— src/calibrate.py",
         extract_source("src/calibrate.py", "def threshold_at_fpr(", "def main(")),
        ("（6）Kirchenbauer 水印检测 z 分数 —— src/watermark/kirchenbauer.py",
         extract_source("src/watermark/kirchenbauer.py", "def detect(", "def ", max_lines=30)),
    ]
    for title, code in snippets:
        para(doc, title, bold=True, size=9.5)
        code_block(doc, code)
    page_break(doc)

    # ======================= 3 对照测试数据
    doc.add_heading("3  对照测试数据", level=1)
    doc.add_heading("3.1 基础检测总体结果（744 条测试集：372 人类 + 372 ChatGPT）", level=2)
    dtype = {"hc3": "分类器", "gltr_lite": "统计", "fast_detect_gpt": "零样本曲率", "ppl_baseline": "统计",
             "mage": "分类器", "openai": "分类器", "radar": "分类器", "binoculars_lite": "代理"}
    rows = []
    for det in d["dets"]:
        m = d["overall"][det]; c = d["conf"][det]
        rows.append([det, dtype[det], m["auroc"], f"{float(m['tpr@fpr1'])*100:.1f}%", m["f1"],
                     f"{c['fp']}/{c['n_h']}（{c['fp']/c['n_h']*100:.1f}%）", f"{d['thr'][det]['threshold']:.4f}"])
    table(doc, ["检测器", "类别", "AUROC", "TPR@校准阈值", "F1", "测试集误报（FPR）", "校准阈值"], rows, font_size=8.5)
    caption(doc, "表 3-1  8 个检测器基础检测结果（data/results_basic.csv 5952 行 = 744×8；阈值来自 data/thresholds.json）")
    bullet(doc, "**hc3** 在域内近乎完美（AUROC 0.9999、TPR 100%），但它在同分布 HC3 上微调，属于域内结果，不能外推到其他模型/文体。")
    bullet(doc, "**fast_detect_gpt** 是统计/零样本类中最强：AUROC 0.9935、TPR 92.7%，仅一次前向；与论文更强模型对的数值不可直接对标。")
    bullet(doc, "**radar** AUROC 0.8652 但校准阈值下 TPR 仅 1.3%：仅追加 5 对 open_qa 后阈值从 0.9950 跳至 0.9988、TPR 从 20.1% 跌至 1.3%，暴露小校准集阈值的不稳定性。")
    bullet(doc, "**binoculars_lite** 是失败代理：gpt2/distilgpt2 交叉困惑度比方向分文体不一致（AUROC 0.6003），不能代表官方 Binoculars。")

    doc.add_heading("3.2 分文体与分长度切片", level=2)
    rows = []
    for det in d["dets"]:
        cells = [det]
        for g in genres:
            m = next((r for r in d["metrics"] if r["detector"] == det and r["slice"] == "genre" and r["value"] == g), None)
            cells.append(f"{float(m['tpr@fpr1'])*100:.1f}% ({m['n']})" if m else "—")
        rows.append(cells)
    table(doc, ["检测器"] + genres, rows, font_size=7.8)
    caption(doc, "表 3-2  分文体 TPR@校准阈值（括号内为该文体样本数 n；open_qa 扩充后 n=104）")
    rows = []
    for det in d["dets"]:
        cells = [det]
        for bucket in ("short(<700)", "mid(700-1000)", "long(1000+)"):
            m = next((r for r in d["metrics"] if r["detector"] == det and r["slice"] == "length"
                      and r["value"].startswith(bucket.split("(")[0])), None)
            if m is None and bucket.startswith("long"):
                m = next((r for r in d["metrics"] if r["detector"] == det and r["slice"] == "length"
                          and r["value"].startswith("long")), None)
            cells.append(f"{float(m['tpr@fpr1'])*100:.1f}% ({m['n']})" if m else "—")
        rows.append(cells)
    table(doc, ["检测器", "short (<700)", "mid (700–1000)", "long (>1000)"], rows, font_size=8)
    caption(doc, "表 3-3  分长度 TPR@校准阈值（短文本普遍弱于长文本）")

    doc.add_heading("3.3 误报案例（22 条越阈人类文本）", level=2)
    fp = d["fp"]
    by_det = Counter(); by_det_genre = defaultdict(Counter); by_genre = Counter()
    for r in fp:
        for det in r["detectors_over_threshold"].split("|"):
            by_det[det] += 1; by_det_genre[det][r["genre"]] += 1
        by_genre[r["genre"]] += 1
    para(doc, f"在 372 条人类测试文本中，8 个检测器合计标记 **{len(fp)} 条**（检测器级越阈 {sum(int(r['n_detectors_over_threshold']) for r in fp)} 次；"
              f"{sum(1 for r in fp if int(r['n_detectors_over_threshold']) >= 2)} 条被 ≥2 个检测器同时标记），"
              f"文体分布：" + "、".join(f"{k} {v}" for k, v in by_genre.most_common()) + "。")
    rows = [[det, by_det[det], "、".join(f"{g} {c}" for g, c in by_det_genre[det].most_common())] for det in d["dets"] if by_det[det]]
    table(doc, ["检测器", "越阈人类文本数", "文体分布"], rows, font_size=8.5)
    caption(doc, "表 3-4  误报（越阈）按检测器统计")
    rows = []
    for r in fp:
        rows.append([r["id"], r["genre"], r["n_detectors_over_threshold"], r["detectors_over_threshold"]])
    table(doc, ["样本 id", "文体", "越阈检测器数", "越阈检测器"], rows, font_size=7.5)
    caption(doc, "表 3-5  22 条越阈人类文本逐条列表（逐条 8 检测器分数与归因见 data/false_positive_cases.csv）")
    bullet(doc, "误报集中于百科/说明文与短问答：wiki_qa 11 + medicine_qa 4 + finance_qa 1 = 16/22（73%），另有 open_qa 4 条——「写作风格规整」与「简短口语回答」本身被惩罚。")
    bullet(doc, "统计/曲率类误报部分同源（ppl_baseline 与 gltr_lite 有 2 条完全重合，fast_detect_gpt 的 2 条中 1 条与它们重合）；不同类检测器误报来源不同（hc3 偏 wiki/open_qa，radar/mage/openai 偏 medicine/finance/wiki）。")

    doc.add_heading("3.4 Unicode 结构性规避矩阵（1116 条规避 AI 文本 × 8 检测器 = 8928 行）", level=2)
    rows = []
    for det in d["dets"]:
        e = d["evasion"][det]
        rows.append([det, f"{e['base']:.4f}",
                     f"{e['light']:.4f}（{e['light_tpr']*100:.1f}%）",
                     f"{e['medium']:.4f}（{e['medium_tpr']*100:.1f}%）",
                     f"{e['heavy']:.4f}（{e['heavy_tpr']*100:.1f}%）"])
    table(doc, ["检测器", "基线 AUROC", "light 2%（TPR）", "medium 5%（TPR）", "heavy 10%（TPR）"], rows, font_size=8)
    caption(doc, "表 3-6  Unicode 同形字/零宽字符扰动下的 AUROC 与校准阈值 TPR（data/results_evaded.csv）")
    bullet(doc, "扰动定义：light/medium = 2%/5% 拉丁字母替换为西里尔/希腊同形字；heavy = 10% 同形字 + 零宽字符混合（seed 固定可复现）。")
    bullet(doc, "结论：统计类检测器最脆弱（ppl_baseline heavy AUROC 0.038；gltr_lite light 即 0.476）；openai 在 light 即跌破随机（0.432）；hc3/mage 对轻/中度更鲁棒但在 heavy 下崩溃；fast_detect_gpt 的 heavy 排序最稳（0.731），但阈值下 TPR 仅 6.2%。")
    bullet(doc, "防御成本极低：零宽字符可被正则检出，同形字可被 Unicode 规范化恢复——「易被绕过，但也可低成本防御」。")

    doc.add_heading("3.5 水印混排衰减", level=2)
    rows = []
    for r in d["wm"]:
        rows.append([r["strength"], r["avg_tokens"], f"{float(r['tpr'])*100:.0f}%", r["n_trials"]])
    table(doc, ["水印内容占比", "平均 token 数", "TPR（z>4）", "试验次数"], rows, font_size=9)
    caption(doc, "表 3-7  Kirchenbauer 水印在 copy-paste 混排下的检出率（data/watermark_decay.csv；20 条 GPT-2 真实生成文本；人类误报 0/20）")
    para(doc, "混排强度曲线为真实混排实验；「改写强度」衰减曲线未在本机实测（需 LLM 改写 API），以文献对照替代（见 3.7 与 report/substitutions.md S-06）。")

    doc.add_heading("3.6 校准阈值与稳定性记录", level=2)
    rows = []
    for det in d["dets"]:
        t = d["thr"][det]
        rows.append([det, t.get("fpr_target"), t.get("n_human"), t.get("n_ai"),
                     f"{t['threshold']:.4f}", f"{t.get('calibrated_tpr_at_threshold', 0)*100:.1f}%"])
    table(doc, ["检测器", "目标 FPR", "校准人类 n", "校准 AI n", "校准阈值", "校准集 TPR"], rows, font_size=8.5)
    caption(doc, "表 3-8  校准阈值明细（data/thresholds.json；每个检测器均输出「human 仅 88 条，阈值不稳定」警告）")
    bullet(doc, "校准集仅 88 条人类样本，FPR≤1% 的阈值实际取「严格大于人类最高分」；测试集 FPR 因此高于名义 1%（hc3 2.4%、ppl_baseline 1.1%、mage 1.1%）。")
    bullet(doc, "敏感性实证：2026-12-29 追加 5 对 open_qa 样本后，radar 阈值 0.9950 → 0.9988（新人类样本 0.9988），测试 TPR 20.1% → 1.3%；gltr_lite 重拟合后阈值 0.0020 → 0.9326（人类最高分 0.9326），TPR 79.6% → 84.4%。")

    doc.add_heading("3.7 文献对照数据（未实测项）", level=2)
    lit_md = (ROOT / "data/literature_benchmarks.md").read_text(encoding="utf-8")
    # 只取前三节的表格
    sections = re.split(r"\n## ", lit_md)
    for sec in sections[1:4]:
        lines = sec.split("\n")
        title = lines[0].strip()
        doc.add_heading(title, level=3)
        tbl_start = next((i for i, l in enumerate(lines) if l.strip().startswith("|")), None)
        if tbl_start is not None:
            rows, _ = parse_md_table(lines, tbl_start)
            if rows:
                table(doc, rows[0], rows[1:], font_size=7.5)
    para(doc, "注：以上为文献报告值，逐条标注出处（references.bib 编号见第 6 节）；未在本机复现的检测器与改写攻击均以文献数据替代，"
              "详见 report/substitutions.md。数据来源与许可见 data/SOURCES.md。", size=9, color=GRAY)
    page_break(doc)

    # ======================= 4 对比图表
    doc.add_heading("4  对比图表", level=1)
    para(doc, "以下 6 张真实数据图表均由 figures/ 下独立脚本生成（输入为 data/ 内真实实验结果；另在 data/demo/ 有 6 张合成数据图仅用于管线自测）。")
    figs = [
        ("fig_roc.png", "图 4-1  ROC 曲线（8 个检测器，744 条测试集）",
         "hc3 曲线贴近左上角（域内 AUROC 0.9999），fast_detect_gpt / gltr_lite / ppl_baseline / mage / openai 紧随其后；radar 明显偏弱；"
         "binoculars_lite（代理）接近对角线，仅作管线演示。"),
        ("fig_scores.png", "图 4-2  人类 vs AI 分数分布直方图（各检测器分数尺度不同，按实际范围分箱）",
         "除代理模型外各检测器人类与 AI 分布分离明显；radar 与 openai 的 AI 分布向低分端拖尾，解释了校准阈值下 TPR 偏低。"),
        ("fig_metrics.png", "图 4-3  检测器总体指标对比（AUROC / TPR@校准阈值 / F1）",
         "AUROC 与 TPR 的落差（尤其 radar、openai）直观呈现「高 AUROC ≠ 高 TPR」与小校准集阈值的不稳定性。"),
        ("fig_heatmap.png", "图 4-4  规避削弱热力图（基线 AUROC − 规避后 AUROC，对 3 个强度取均值）",
         "统计类与 openai 颜色最深（被削弱最狠），fast_detect_gpt 与 hc3 / mage 较浅；binoculars_lite 代理出现负值（代理模型失效的表现）。"),
        ("fig_evade_bar.png", "图 4-5  规避后各检测器 TPR@校准阈值（unicode 三强度）",
         "light 扰动下 hc3 仍有 95.7% TPR、fast_detect_gpt 50.5%、mage 46.5%，其余检测器已 ≤5.9%；medium/heavy 后大部分归零。"),
        ("fig_watermark_decay.png", "图 4-6  水印混排衰减曲线（TPR 随水印内容占比下降）",
         "原文与 75% 混排 TPR 100%，50% 混排 90%，25% 混排骤降至 5%——copy-paste 混排比改写更有效，与文献 [kirchenbauer2024reliability] 方向一致。"),
    ]
    for fn, cap, note in figs:
        figure(doc, FIG / fn, cap)
        para(doc, note, size=9.5, color=GRAY)
    page_break(doc)

    # ======================= 5 风险与伦理分析报告
    doc.add_heading("5  风险与伦理分析报告", level=1)
    para(doc, "以下为 report/ethics_report.md 全文（每一条论述均标注 [真实] 或 [文献] 来源）：", size=9.5, color=GRAY)
    ethics = (ROOT / "report/ethics_report.md").read_text(encoding="utf-8")
    # 去掉首行标题，避免与一级标题重复
    ethics_body = re.sub(r"^# .*\n", "", ethics, count=1)
    ethics_body = re.sub(r"(?m)^## (\d+)\. ", r"## 5.\1 ", ethics_body)
    render_markdown(doc, ethics_body, base_heading=1)
    page_break(doc)

    # ======================= 6 参考文献
    doc.add_heading("6  参考文献", level=1)
    bib = parse_bib(ROOT / "references.bib")
    for idx, (etype, key, fields) in enumerate(bib, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(f"[{idx}] "); r.bold = True; r.font.size = Pt(9.5)
        add_rich_runs(p, format_reference(etype, fields), size=9.5)
        r = p.add_run(f"  （{key}）"); r.font.size = Pt(8); r.font.color.rgb = GRAY
    para(doc, "说明：参考文献共 16 条，来自 references.bib；2026-12-29 通过 arXiv API 核实了 tufts2024practical（arXiv:2412.05139）与 "
              "cheng2025adversarial（arXiv:2506.07001）的作者/标题/摘要，并修正了把 arXiv:2412.05139 的 OOD 结果误记在 OpenAI RoBERTa 名下的引用错误"
              "（该文评测的 7 个检测器为 RADAR、Wild、T5Sentinel、Fast-DetectGPT、PHD、LogRank、Binoculars，不含 OpenAI RoBERTa）。",
         size=9, color=GRAY)
    page_break(doc)

    # ======================= 附录
    doc.add_heading("附录 A  门禁状态（G0–G7）", level=1)
    gates = [
        ["S0", "G0", "通过（2 项替代）", "survey/detector_comparison.md；survey/notes.md；15 条文献；SynthID 与官方 Binoculars 以 S-01/S-02 替代"],
        ["S1", "G1", "通过", "920 条配对库；data/build_log.md；--validate PASS"],
        ["S2", "G2", "通过", "results_basic.csv 5952 行、metrics.csv 88 行、ROC/分数/指标图"],
        ["S3", "G3", "有条件通过", "unicode×8 矩阵 8928 行 + 水印混排曲线；API 改写等以 S-05~S-07 替代"],
        ["S4", "G4", "通过", "report/flaw_analysis.md；false_positive_cases.csv 22 条"],
        ["S5", "G5", "通过", "tools/deai_tool；report/judgment_workflow.md"],
        ["S6", "G6", "通过", "report/ethics_report.md"],
        ["S7", "G7", "通过", "公开仓库 github.com/YYX1000/ai-text-detection-study；MIT + NOTICE；自测链；权重清单"],
    ]
    table(doc, ["阶段", "门禁", "状态", "核心证据"], gates, font_size=8.5)
    caption(doc, "表 A-1  阶段门禁状态（详见 PROGRESS.md 与 GATES.md）")

    doc.add_heading("附录 B  替代方案与残余风险（S-01 ~ S-09）", level=1)
    subs = [
        ["S-01", "SynthID-Text 冒烟/复现", "Kirchenbauer 水印实测 + 文献 [dathathri2024synthid]", "SynthID 未实测（jax[cuda] 无法在 Windows CPU 安装）"],
        ["S-02", "官方 Binoculars（Falcon-7B×2）", "binoculars_lite 代理（已标注不可代表官方）+ 文献 [hans2024binoculars]", "官方模型未运行（无 GPU）"],
        ["S-03", "官方 Fast-DetectGPT / 更大模型对", "按论文自实现 fast_detect_gpt（GPT-2 对，全量真实运行）+ 文献对照", "数值不可与论文模型对标"],
        ["S-04", "官方 DetectGPT 全量", "detectgpt_lite 冒烟 + 白盒方向验证 + 文献 [krishna2023dipper][cheng2025adversarial]", "无全量实测；黑盒失配方向反向"],
        ["S-05", "4 种 API 改写规避实测", "代码就绪 + 文献对照；unicode 规避为唯一实测手段", "改写类无本项目实测"],
        ["S-06", "水印改写强度衰减曲线", "4 级混排衰减真实曲线 + --synthetic 管线验证（demo）+ 文献", "改写强度曲线未产出"],
        ["S-07", "人工润色", "操作规程 + 定性成本说明", "无数值实测"],
        ["S-08", "多模型切片 / 人工对照文本", "未替代，登记为扩展待办（脚手架就绪）", "结论仅覆盖 ChatGPT-3.5 vs HC3 人类"],
        ["S-09", "GitHub 发布", "已解除：2026-12-29 推送公开仓库 github.com/YYX1000/ai-text-detection-study", "—"],
    ]
    table(doc, ["编号", "原要求", "替代方案", "残余风险"], subs, widths=[1.2, 3.6, 6.6, 5.6], font_size=8)
    caption(doc, "表 B-1  替代方案登记摘要（全文见 report/substitutions.md；原则：绝不伪造真实运行数据）")

    doc.add_heading("附录 C  数据与脚本索引", level=1)
    idxs = [
        ["data/samples.jsonl + data/calibration.jsonl", "配对样本库 920 条（测试 744 / 校准 176）"],
        ["data/results_basic.csv", "8 检测器 × 744 条真实基础检测分数（5952 行）"],
        ["data/results_calibration.csv", "8 检测器 × 176 条校准分数（1408 行）"],
        ["data/results_evaded.csv", "8 检测器 × 1116 条 unicode 规避分数（8928 行）"],
        ["data/metrics.csv + data/thresholds.json", "总体/切片指标（88 行）与校准阈值、gltr_lite 权重"],
        ["data/false_positive_cases.csv", "22 条越阈人类文本逐条分数与归因"],
        ["data/watermark_samples.jsonl + data/watermark_decay.csv", "20 条 GPT-2 水印生成样本 + 混排衰减"],
        ["data/literature_benchmarks.md + references.bib", "文献对照数据与 16 条参考文献"],
        ["data/build_log.md + data/SOURCES.md", "样本库构建/扩充日志与许可声明"],
        ["data/demo/", "合成数据（管线自测用，明确标注 demo，不冒充实验结果）"],
        ["report/flaw_analysis.md / judgment_workflow.md / ethics_report.md / substitutions.md", "缺陷归因 / 教师研判流程 / 伦理报告 / 替代方案登记"],
        ["figures/out/fig_*.png", "6 张真实数据图表（及 6 张 demo 图）"],
        ["tools/download_models.py + tools/models_manifest.json", "权重下载与 SHA-256 校验（7 模型 46 文件）"],
    ]
    table(doc, ["文件 / 目录", "内容"], idxs, widths=[7.2, 10.0], font_size=8.5)
    caption(doc, "表 C-1  实验数据与脚本索引（完整清单见仓库 https://github.com/YYX1000/ai-text-detection-study）")

    # 页脚声明
    doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("（注：文档部分内容可能由 AI 生成；本报告由 tools/build_report_docx.py 自动生成于 2026-12-29）")
    r.font.size = Pt(8); r.font.color.rgb = GRAY; r.italic = True

    _enable_update_fields(doc)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=str(ROOT / "report" / "ai-text-detection-study_report.docx"))
    args = ap.parse_args()
    out = build(args.output)
    print(f"saved {out} ({out.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
