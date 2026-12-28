#!/usr/bin/env python3
"""Build styled 6x9 PDFs for _extra/*.txt essays from 'Severin Aequus Books.dotx'.

usage: build_pdfs.py REPO_ROOT OUT_DIR NAME [NAME ...]   (NAME = txt basename without .txt)

Builds a .docx from the template's styles (Heading 1 title, Subtitle year + author,
Body Text, Heading 3 for all-caps section lines), converts it with headless
LibreOffice, then trims the page to exactly 432x648 pt (LibreOffice rounds 9in up).
Writes OUT_DIR/NAME.pdf and leaves OUT_DIR/NAME.docx behind (delete it).

Needs: python-docx and pypdf (pip), soffice, and the fonts EB Garamond and
Cormorant Garamond (incl. a "Cormorant Garamond SemiBold" family) installed in
~/.local/share/fonts. LibreOffice silently substitutes missing fonts, so check
the result with `pdffonts`.

Per-essay quirks live in the tables below (titles from the filename, missing
years, subtitles, the play script).
"""
import io, os, re, shutil, subprocess, sys, zipfile
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, Twips
from docx.enum.text import WD_ALIGN_PARAGRAPH

AUTHOR = "Severin Aequus"
TITLE_FROM_FILENAME = {
    "Monogamy_-_Just_Relax", "Poly_Relationship_Hierarchies",
    "The_Mardi_Gras_Effect", "Why_Do_Women_Lie_During_Courtship",
}
YEAR_OVERRIDE = {"The_Mardi_Gras_Effect": "2025", "I_Scents_That_I_Love_You": "2025"}
DROP_LINE_RE = {"The_Mardi_Gras_Effect": re.compile(r"^Title:")}
SUBTITLE = {"A_New_Model_of_Human_Relationship_Categorization": True}
SCRIPT = {"The_Mardi_Gras_Effect"}

DATE_RE = re.compile(r"^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), \w+ \d{1,2}, (\d{4})$")
TIME_RE = re.compile(r"^\d{1,2}:\d{2} [AP]M$")
YEAR_RE = re.compile(r"^(\d{4})$")
LIST_RE = re.compile(r"^(\d+)\.(?:\t| )\s*(.*)$")
LEADIN_RE = re.compile(r"^(Question|Answer|Q|A\d*|Severin Aequus|Me|Other Person|Sacha Mirage|Situation|Setting|Women|Men|Explanation|Counterpoint|Competition|Result|Scene \d+:[^:]*):")
BULLET_RE = re.compile(r"^(?:•|-)\s+(.*)$")
RULE_RE = re.compile(r"^-{3,}\s*(.*?)\s*-{3,}$|^-{3,}$")
CAPS_RE = re.compile(r"^[A-Z][A-Z &/]{2,40}$")
SPEAKER_RE = re.compile(r"^[A-Z][\w .'-]{0,30}:$")


def open_template(dotx):
    buf = io.BytesIO()
    with zipfile.ZipFile(dotx) as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(b"wordprocessingml.template.main+xml", b"wordprocessingml.document.main+xml")
            zout.writestr(item, data)
    buf.seek(0)
    doc = Document(buf)
    body = doc.element.body
    for p in list(body.iterchildren()):
        if p.tag.endswith("}p"):
            body.remove(p)
    return doc


def parse(name, text):
    lines = [l.rstrip("\r") for l in text.replace("\r\n", "\n").split("\n")]
    # strip a leading [HOST BRIEFING ...] ... [END BRIEFING] block
    if lines and lines[0].startswith("[HOST BRIEFING"):
        end = next(i for i, l in enumerate(lines) if l.strip() == "[END BRIEFING]")
        lines = lines[end + 1:]
    if name in DROP_LINE_RE:
        lines = [l for l in lines if not DROP_LINE_RE[name].match(l.strip())]
    while lines and not lines[0].strip():
        lines.pop(0)

    year = None
    if name in SCRIPT:
        title = None  # the script has no title line of its own
    else:
        title = lines.pop(0).strip()
        if lines and (m := DATE_RE.match(lines[0].strip())):
            year = m.group(2); lines.pop(0)
            if lines and TIME_RE.match(lines[0].strip()):
                lines.pop(0)
        elif lines and (m := YEAR_RE.match(lines[0].strip())):
            year = m.group(1); lines.pop(0)
        if lines and lines[0].strip() == AUTHOR:
            lines.pop(0)
    if name in TITLE_FROM_FILENAME or title is None:
        title = name.replace("_-_", " - ").replace("_", " ")
    year = YEAR_OVERRIDE.get(name, year)
    if year is None:
        raise SystemExit(f"{name}: no year found")

    while lines and not lines[0].strip():
        lines.pop(0)
    subtitle = None
    if SUBTITLE.get(name):
        subtitle = lines.pop(0).strip()
        while lines and not lines[0].strip():
            lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return title, year, subtitle, lines


import unicodedata

def add_text(p, text, bold=False, italic=False):
    """Add text, turning Unicode 'mathematical' bold/italic letters into real bold/italic runs."""
    seg, cur = [], (bold, italic)
    def flush():
        if seg:
            r = p.add_run("".join(seg)); r.bold = cur[0] or None; r.italic = cur[1] or None
            seg.clear()
    for ch in text:
        st = (bold, italic)
        if 0x1D400 <= ord(ch) <= 0x1D7FF:
            n = unicodedata.name(ch, "")
            st = (bold or "BOLD" in n, italic or "ITALIC" in n or "SCRIPT" in n)
            ch = unicodedata.normalize("NFKC", ch)
        if st != cur:
            flush(); cur = st
        seg.append(ch)
    flush()


def body_par(doc, text, name, state):
    s = text.strip()
    if not s:
        return doc.add_paragraph(style="Body Text")
    if text.startswith("|") or text.startswith("    "):   # ASCII diagram: keep spacing, monospace
        p = doc.add_paragraph(style="Body Text")
        r = p.add_run(text.rstrip()); r.font.name = "Liberation Mono"; r.font.size = Pt(8)
        p.paragraph_format.keep_with_next = True
        return p
    if state.get("after_list") and not LIST_RE.match(s) and not BULLET_RE.match(s):
        p = doc.add_paragraph(style="Body Text")
        p.paragraph_format.left_indent = Twips(720)
        add_text(p, s)
        return p
    m = LIST_RE.match(s); b = BULLET_RE.match(s)
    if m or b:
        p = doc.add_paragraph(style="Body Text")
        pf = p.paragraph_format
        pf.left_indent = Twips(720); pf.first_line_indent = Twips(-360)
        pf.tab_stops.add_tab_stop(Twips(720))
        if m:
            add_text(p, f"{m.group(1)}.\t{m.group(2)}")
        else:
            add_text(p, f"\u2022\t{b.group(1)}")
        return p
    if (r := RULE_RE.match(s)):
        label = r.group(1) if r.lastindex else None
        if label:   # labeled divider ("--- Q & A ---") -> section heading
            return doc.add_paragraph(label, style="Heading 3")
        p = doc.add_paragraph(style="Body Text")   # plain divider -> centered scene break
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run("*  *  *")
        return p
    if CAPS_RE.match(s) and name not in SCRIPT:   # all-caps line -> section heading
        return doc.add_paragraph(s, style="Heading 3")
    p = doc.add_paragraph(style="Body Text")
    if name in SCRIPT:
        if SPEAKER_RE.match(s) or s.startswith("Scene "):
            p.add_run(s).bold = True
            p.paragraph_format.keep_with_next = True
            if s.startswith("Scene "):
                p.paragraph_format.space_before = Pt(12)
            return p
        if s.startswith("(") and s.endswith(")"):
            p.add_run(s).italic = True
            return p
    # epigraph: a quoted first line followed by a "--" attribution
    if state.get("epigraph", 0) > 0:
        state["epigraph"] -= 1
        add_text(p, s, italic=True)
        return p
    if (m := LEADIN_RE.match(s)):
        p.add_run(m.group(0)).bold = True
        add_text(p, s[len(m.group(0)):])
        return p
    add_text(p, s)
    return p


def add_table(doc, rows):
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=0, cols=ncol)
    t.style = doc.styles["Table Grid"] if "Table Grid" in [st.name for st in doc.styles] else None
    for i, r in enumerate(rows):
        cells = t.add_row().cells
        for j in range(ncol):
            txt = r[j].strip() if j < len(r) else ""
            cp = cells[j].paragraphs[0]; cp.style = doc.styles["Body Text"]
            for run_p in [cp]:
                add_text(run_p, txt, bold=(i == 0))
                for run in run_p.runs: run.font.size = Pt(9)
    set_borders(t)
    # text block is 5in = 7200tw; give the description column half of it
    t.autofit = False
    W = 7200; first = W * 45 // 100; other = (W - first) // (ncol - 1)
    for row in t.rows:
        for j, c in enumerate(row.cells):
            c.width = Twips(first if j == 0 else other)
    for j, col in enumerate(t.columns):
        col.width = Twips(first if j == 0 else other)
    doc.add_paragraph(style="Body Text")


def set_borders(t):
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    tblPr = t._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for e in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{e}")
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "808080")
        b.append(el)
    tblPr.append(b)


def build(repo, outdir, name):
    src = os.path.join(repo, "_extra", name + ".txt")
    title, year, subtitle, lines = parse(name, open(src, encoding="utf-8").read())
    doc = open_template(os.path.join(repo, "Severin Aequus Books.dotx"))

    doc.add_paragraph(title, style="Heading 1")
    doc.add_paragraph(year, style="Subtitle")
    doc.add_paragraph(AUTHOR, style="Subtitle")
    if subtitle:
        doc.add_paragraph(subtitle, style="Subtitle")

    state = {}
    first = next((l.strip() for l in lines if l.strip()), "")
    nonblank = [l.strip() for l in lines if l.strip()]
    if first[:1] in "\"“" and len(nonblank) > 1 and nonblank[1].startswith("--"):
        state["epigraph"] = 2

    # Heading 3 carries its own space before/after, so drop blank lines next to headings
    def is_heading(l):
        st = l.strip(); r = RULE_RE.match(st)
        return bool(r and r.lastindex and r.group(1)) or (bool(CAPS_RE.match(st)) and name not in SCRIPT)
    def near_heading(k):
        j = k
        while j > 0 and not lines[j - 1].strip(): j -= 1
        if j > 0 and is_heading(lines[j - 1]): return True
        j = k
        while j + 1 < len(lines) and not lines[j + 1].strip(): j += 1
        return j + 1 < len(lines) and is_heading(lines[j + 1])
    lines = [l for k, l in enumerate(lines) if l.strip() or not near_heading(k)]

    prev_speaker = False
    i = 0
    while i < len(lines):
        l = lines[i]
        # tab-separated block -> table (a tab-less line inside it continues the next row)
        if l.count("\t") >= 2:
            rows = []
            while i < len(lines) and lines[i].strip():
                cur = lines[i]
                if "\t" not in cur and i + 1 < len(lines) and "\t" in lines[i + 1]:
                    lines[i + 1] = cur.strip() + " " + lines[i + 1]; i += 1; continue
                if "\t" not in cur:
                    break
                rows.append(cur.split("\t")); i += 1
            add_table(doc, rows)
            continue
        i += 1
        # in a script, drop the blank line between a speaker label and their line
        if name in SCRIPT and prev_speaker and not l.strip():
            continue
        body_par(doc, l, name, state)
        st = l.strip()
        state["after_list"] = bool(st) and (bool(LIST_RE.match(st)) or (state.get("after_list", False) and not BULLET_RE.match(st)))
        prev_speaker = name in SCRIPT and bool(SPEAKER_RE.match(l.strip()))

    cp = doc.core_properties
    cp.title = title; cp.author = AUTHOR; cp.last_modified_by = AUTHOR
    cp.subject = ""; cp.keywords = ""; cp.comments = ""; cp.category = ""

    # An East Asian Word option (in the template) that makes LibreOffice 26.8
    # widen the space at every change of formatting to half an em.
    for e in list(doc.settings.element.iter(qn("w:balanceSingleByteDoubleByteWidth"))):
        e.getparent().remove(e)

    docx_path = os.path.join(outdir, name + ".docx")
    doc.save(docx_path)
    env = dict(os.environ, XDG_DATA_HOME=os.path.expanduser("~/.local/share"))
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", outdir, docx_path],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    pdf_path = os.path.join(outdir, name + ".pdf")
    fix_page_size(pdf_path)
    print(pdf_path)


def fix_page_size(path, w=432, h=648):
    """LibreOffice rounds 9in to 229mm (649.16pt); trim the excess off the bottom margin."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import RectangleObject
    r = PdfReader(path)
    wr = PdfWriter(clone_from=r)
    for page in wr.pages:
        top = float(page.mediabox.top)
        box = RectangleObject([0, top - h, w, top])
        page.mediabox = box; page.cropbox = box
    wr.add_metadata(r.metadata or {})
    with open(path, "wb") as f:
        wr.write(f)


if __name__ == "__main__":
    repo, outdir, *names = sys.argv[1:]
    os.makedirs(outdir, exist_ok=True)
    for n in names:
        build(repo, outdir, n)
