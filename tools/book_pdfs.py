#!/usr/bin/env python3
"""Cut essay PDFs out of the books, with the author's name on every page.

    book_pdfs.py cut   BOOK.pdf  FIRST LAST            OUT.pdf
    book_pdfs.py build BOOK.docx "First heading" "Next heading" "Book title" OUT.pdf
    book_pdfs.py name  ESSAY.docx                      OUT.pdf

cut    copies pages FIRST..LAST (PDF page numbers, not printed ones) of a
       finished book. The tags (headings, paragraphs, lists, footnotes) of those
       pages are kept; tags, bookmarks and links that lead to other pages are
       removed, so nothing else from the book stays inside the file.
build  makes the PDF from a manuscript that has no printed edition yet: the
       part from one heading up to the next, on the hardcover's 6x9 page, with
       its running heads (author on odd pages, book title on even) and footer.
name   for an essay that is in no book: puts the author's name on a line of its
       own under the year.

Run tools/pdf_metadata.py afterwards. Needs pikepdf and python-docx (pip);
build and name also need soffice; the fonts come from tools/fonts.
"""
import copy
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

AUTHOR = "Severin Aequus"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ---------------------------------------------------------------- cut
def cut(book, first, last, out):
    import pikepdf
    from pikepdf import Array, Dictionary, Name

    pdf = pikepdf.open(book)
    del pdf.pages[last:]
    del pdf.pages[:first - 1]
    kept = {p.obj.objgen for p in pdf.pages}
    root = pdf.Root
    for key in ("/Outlines", "/Names", "/Dests", "/OpenAction", "/Metadata", "/Threads", "/PieceInfo", "/AA"):
        if key in root:
            del root[key]
    root.PageLabels = Dictionary(Nums=Array([0, Dictionary(S=Name.D, St=first)]))

    # Links to pages that are gone.
    dead = 0
    for page in pdf.pages:
        for key in ("/B", "/PieceInfo", "/Metadata", "/Thumb", "/AA"):
            if key in page.obj:
                del page.obj[key]
        if "/Annots" not in page.obj:
            continue
        keep = []
        for a in page.obj.Annots:
            dest = a.get("/Dest")
            act = a.get("/A")
            if dest is None and act is not None and act.get("/S") == "/GoTo":
                dest = act.get("/D")
            alive = dest is None or (isinstance(dest, pikepdf.Array) and dest[0].objgen in kept)
            if alive:
                keep.append(a)
            else:
                dead += 1
        page.obj.Annots = Array(keep)
    annots = {a.objgen for p in pdf.pages for a in p.obj.get("/Annots", [])}

    # The tag tree: keep only what marks something on a kept page.
    tree = root.get("/StructTreeRoot")
    if tree is not None:
        def kids(node):
            k = node.get("/K")
            if k is None:
                return []
            return list(k) if isinstance(k, pikepdf.Array) else [k]

        def prune(node, page):
            """True if node still marks something; page is the inherited /Pg."""
            page = node.get("/Pg", page)
            new = []
            for k in kids(node):
                if isinstance(k, pikepdf.Dictionary):
                    t = k.get("/Type")
                    if t == "/MCR":
                        ok = k.get("/Pg", page).objgen in kept
                    elif t == "/OBJR":
                        ok = k.Obj.objgen in annots
                    else:
                        ok = prune(k, page)
                else:  # a bare MCID
                    ok = page is not None and page.objgen in kept
                if ok:
                    new.append(k)
            if "/Pg" in node and node.Pg.objgen not in kept:
                del node["/Pg"]
            for ref in ("/Ref",):
                if ref in node:
                    del node[ref]
            if new:
                node.K = Array(new) if len(new) > 1 else new[0]
            return bool(new)

        sys.setrecursionlimit(10000)
        tops = [k for k in kids(tree) if prune(k, None)]
        tree.K = Array(tops)
        if "/IDTree" in tree:
            del tree["/IDTree"]
        # Page -> tag lookup, for the kept pages and annotations only.
        used = {int(p.obj.StructParents) for p in pdf.pages if "/StructParents" in p.obj}
        used |= {int(a.StructParent) for p in pdf.pages for a in p.obj.get("/Annots", []) if "/StructParent" in a}
        nums = {}

        def walk(n):
            if "/Nums" in n:
                it = list(n.Nums)
                for i in range(0, len(it), 2):
                    if int(it[i]) in used:
                        nums[int(it[i])] = it[i + 1]
            for k in n.get("/Kids", []):
                walk(k)
        walk(tree.ParentTree)
        tree.ParentTree = pdf.make_indirect(Dictionary(Nums=Array([x for k in sorted(nums) for x in (k, nums[k])])))

    pdf.save(out, object_stream_mode=pikepdf.ObjectStreamMode.generate, compress_streams=True)
    print(f"{out}: pages {first}-{last}, {dead} links to other pages removed")


# ---------------------------------------------------------------- docx -> pdf
def to_pdf(doc, out):
    out = Path(out)
    fonts = Path(__file__).resolve().parent / "fonts"
    with tempfile.TemporaryDirectory() as tmp:
        # Use the static Garamonds in tools/fonts and hide any variable ones
        # that are installed: LibreOffice spaces those badly between runs.
        conf = Path(tmp) / "fonts.conf"
        conf.write_text(f"""<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>
<include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<dir>{fonts}</dir><dir>{Path.home()}/.local/share/fonts</dir><cachedir>{tmp}/fc</cachedir>
<selectfont><rejectfont><glob>*Garamond*VariableFont*</glob></rejectfont></selectfont></fontconfig>""")
        env = dict(os.environ, FONTCONFIG_FILE=str(conf))
        # An East Asian Word option that makes LibreOffice widen the space at
        # every change of formatting to half an em.
        for e in list(doc.settings.element.iter(W + "balanceSingleByteDoubleByteWidth")):
            e.getparent().remove(e)
        src = Path(tmp) / (out.stem + ".docx")
        doc.save(src)
        opts = 'pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},"ExportBookmarks":{"type":"boolean","value":"false"}}'
        subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp}/lo", "--headless", "--convert-to", opts,
                        "--outdir", tmp, str(src)], check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import pikepdf
        with pikepdf.open(Path(tmp) / (out.stem + ".pdf")) as pdf:
            for p in pdf.pages:  # LibreOffice rounds 9in up a hair
                for box in ("/MediaBox", "/CropBox", "/TrimBox"):
                    if box in p.obj or box == "/MediaBox":
                        p.obj[box] = pikepdf.Array([0, 0, 432, 648])
            pdf.save(out)
    print(f"{out}: built")


def text(el):
    return "".join(t.text or "" for t in el.iter(W + "t")).strip()


def style(el):
    s = el.find(f"{W}pPr/{W}pStyle")
    return s.get(W + "val") if s is not None else ""


def only_used_notes(doc):
    """LibreOffice pairs notes with their marks by order, not by id, so notes
    left over from other chapters would land under this one's marks."""
    from lxml import etree
    for kind in ("footnote", "endnote"):
        used = [r.get(W + "id") for r in doc.element.body.iter(W + kind + "Reference")]
        for rel in doc.part.rels.values():
            if not rel.reltype.endswith("/" + kind + "s"):
                continue
            tree = etree.fromstring(rel.target_part.blob)
            notes = {n.get(W + "id"): n for n in tree}
            for n in list(tree):
                if n.get(W + "type") in (None, "normal"):
                    tree.remove(n)
            for i in used:
                tree.append(notes[i])
            rel.target_part._blob = etree.tostring(tree, xml_declaration=True, encoding="UTF-8", standalone=True)


def build(book, start, end, title, out):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt

    doc = Document(book)
    body = doc.element.body
    els = list(body.iterchildren())
    heads = [(i, re.sub(r"\s+", " ", text(e))) for i, e in enumerate(els) if style(e).startswith("Heading")]
    a = [i for i, t in heads if t == start]
    if len(a) != 1:
        sys.exit(f"{start!r} found {len(a)} times")
    b = [i for i, t in heads if t == end and i > a[0]]
    if not b:
        sys.exit(f"{end!r} not found after {start!r}")
    top = a[0]
    # Some titles are pushed down the page with blank lines; keep those.
    while top and not text(els[top - 1]) and els[top - 1].tag == W + "p" \
            and not list(els[top - 1].iter(W + "br", W + "sectPr", W + "drawing")):
        top -= 1
    if doc.styles["Heading 2"].paragraph_format.space_before:
        top = a[0]
    part = els[top:b[0]]
    # Trailing blank lines and page breaks belong to the next chapter.
    while part and not text(part[-1]) and not list(part[-1].iter(W + "drawing", W + "tbl")):
        part.pop()
    for br in list(part[-1].iter(W + "br")):
        if br.get(W + "type") == "page":
            br.getparent().remove(br)
    final = body.find(W + "sectPr")
    for e in els:
        if e is not final and e not in part:
            body.remove(e)
    for s in [s for e in part for s in e.iter(W + "sectPr")]:
        s.getparent().remove(s)

    only_used_notes(doc)
    for tbl in (e for e in part if e.tag == W + "tbl"):  # small tables stay on one page
        rows = list(tbl.iter(W + "tr"))
        if len(rows) <= 10:
            for r in rows[:-1]:
                for par in r.iter(W + "p"):
                    par.get_or_add_pPr().get_or_add_keepNext()

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Pt(432), Pt(648)
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Pt(65), Pt(43), Pt(54), Pt(65)
    sec.gutter, sec.header_distance, sec.footer_distance = Pt(0), Pt(36), Pt(36)
    sec.different_first_page_header_footer = False
    doc.settings.odd_and_even_pages_header_footer = True
    if doc.settings.element.find(qn("w:mirrorMargins")) is None:
        doc.settings.element.insert(0, OxmlElement("w:mirrorMargins"))
    pg = final.find(qn("w:pgNumType"))
    if pg is not None:
        final.remove(pg)

    def line(part_, words, field=False):
        part_.is_linked_to_previous = False
        for x in list(part_._element):
            part_._element.remove(x)
        p = part_.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        def run(t=None, fld=None):
            r = p.add_run(t or "")
            r.font.name, r.font.size = "EB Garamond", Pt(10)
            if fld:
                c = OxmlElement("w:fldChar")
                c.set(qn("w:fldCharType"), fld)
                r._r.append(c)
            return r
        if not field:
            run(words)
            return
        run("~ ")
        run(fld="begin")
        i = OxmlElement("w:instrText")
        i.text = " PAGE "
        run()._r.append(i)
        run(fld="end")
        run(" ~")
    line(sec.header, AUTHOR)
    line(sec.even_page_header, title)
    line(sec.footer, None, field=True)
    line(sec.even_page_footer, None, field=True)
    to_pdf(doc, out)


def name(src, out):
    from docx import Document
    doc = Document(src)
    year = next(p for p in doc.paragraphs[:60] if re.fullmatch(r"\d{4}", p.text.strip()))
    new = copy.deepcopy(year._p)
    ts = list(new.iter(W + "t"))
    ts[0].text = AUTHOR
    for t in ts[1:]:
        t.text = ""
    year._p.addnext(new)
    to_pdf(doc, out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 5 and a[0] == "cut":
        cut(a[1], int(a[2]), int(a[3]), a[4])
    elif len(a) == 6 and a[0] == "build":
        build(*a[1:])
    elif len(a) == 3 and a[0] == "name":
        name(*a[1:])
    else:
        sys.exit(__doc__)
