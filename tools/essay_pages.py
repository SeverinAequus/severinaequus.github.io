#!/usr/bin/env python3
"""Make a web page out of every essay PDF.

    essay_pages.py <built site> [Base_Name ...] [--report]

Reads the list pages of a built site (jekyll build --destination <dir>) to
learn which essays the site lists, on which page, and under what title. Then
turns each _<collection>/<name>.pdf into _<collection>/<name>.html, a page
that uses _layouts/essay.html. With names, only those essays are redone.

The PDFs must be tagged (see CLAUDE.md; for the exceptions, BY_POSITION). The tags say what
is a heading, a paragraph, a list, a table or a footnote; running heads and
page numbers are not tagged as text, so they fall away. What tags don't say
is read off the page: centered lines, lines that belong close together, and
line breaks inside a paragraph.

--report lists the text left out and every line break kept, for checking.

Don't edit the .html files by hand: correct the PDF and run this again.
Needs pymupdf and pyyaml (pip).
"""
import html
import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import pymupdf
import yaml

AUTHOR = "Severin Aequus"
ENTRY = re.compile(r'<a class="entry-title" href="/([^"/]+)/([^"/]+)\.pdf"[^>]*>([^<]+)</a>')
ITALIC, BOLD = 2, 16
# What the pictures in an essay show, in order, for readers who can't see them.
FIGURES = {
    "Swing_Low_Sweet_Chariot": ["A small boy pulls the lever of a massive iron bell on a brick base, under a tree hung with moss"],
    "Glossary": ["Diagrams of how the glossary's terms develop into one another. By scale, stability and autonomy: thought-form to egregore. "
                 "By consciousness and purpose: thought-form to servitor to semi-autonomous agent. By coherence: egregore to daimon, then to angel or demon. "
                 "By scope of awareness and identity abstraction: probationer to neophyte to adept, then either to Babe of the Abyss, Magister Templi and Magus, or to Black Brother. "
                 "By individuation: daimon to HGA. By energy and coherence: daimon to god. "
                 "By manifestation: soul and embryo to child; daimon and embryo to moonchild."],
}
# PDFs whose tags are out of order, though the pages look right (LibreOffice does
# this to some lists). These are read by where the lines sit instead.
BY_POSITION = {"Endgame_and_The_Cosmic_Equation"}
# Essays that quote a conversation with an LLM. Their pages add llm-chat.css:
# the speaker's name gets its own line, an arrow (or an emoji) opens a heading,
# and a paragraph that is one whole quotation is set apart as a quote.
CHATS = {"Endgame_and_The_Cosmic_Equation", "Biblical_Infallibility"}
SPEAKER = re.compile(r"<strong><em>([^<:]{1,40}:)</em>(</strong>)?\s*")
ARROW = re.compile(r"(?:<\w+>)*(?:➤|[\U0001f000-\U0001faff\u2600-\u27bf]\ufe0f?)(?:</\w+>)*\s*")
WHOLE = re.compile(r"[\"“][^\"“”]+[\"”]")
# Quotations in the other essays, by how they begin. Spoken lines in a story
# also stand between quotation marks, so these can't be told by rule. An
# attribution below the quotation goes with it.
QUOTES = {
    "A_Third_Party_Vote_is_a_Vote_for_the_Boogey_Man": ["A vote for a third party"],
    "Achieving_Clarity_In_Gender_Studies": ["Pessimism may be"],
    "Addiction": ["Reality is just a crutch"],
    "Anonymity_and_Accountability": ["Joe's stalking you"],
    "Asserting_the_Intellect_Over_Emotions": ["You can't choose who"],
    "Mastering_The_Fine_Arts_of_Apathy_and_Compassion": ["But I don't have any spare"],
    "Money_Is_a_Disease": ["But without money", "But if everything is just free"],
    "Ontological_Analysis_of_Divinity": ["There is no god but man"],
    "Perspectives_on_Sex_Work": ["More thoughts on sex work", "The repression of healthy"],
    "Portrait_of_Panoptic_Spiritual_Misanthropy": ["But my life is going"],
    "Revelations_17": ["Babylon hath been", "Five have fallen"],
    "The_Pleasure_Principle": ["Hypothetical: Lon Milo"],
    "To_Serve_and_Desecrate": ["Double your pleasure"],
    "You_Are_All_Insane": ["OK, theory and psychobabble", "You are currently a member", "Also, while I fully"],
}
PARA = "\x1e"  # a new paragraph inside one tag
FLAGS = pymupdf.TEXT_COLLECT_STRUCTURE | pymupdf.TEXT_PRESERVE_WHITESPACE
# Characters of the Symbol and Wingdings fonts, which come out as private codes.
PRIVATE = {"\uf0b7": "•", "\uf0a7": "▪", "\uf0d8": "➢", "\uf0fc": "✓", "\uf0e0": "→", "\uf0a8": "◻", "\uf076": "❖", "\uf0be": "—"}
BULLETS = "•▪◦○●➢❖✓‣∙·-–o"
LABEL = re.compile(r"^\s*\(?(\d{1,3}|[A-Za-z]|[ivxlc]+)[.)]\s*")
# Words that Word split in two, usually after a capital set in another run.
SPLIT = re.compile(r"\b(T|C|t|Th) (he|here|hat[’']s|hina|ruth|IME|ONCLUSION|ey)\b|(?<=n) (?=[’']t\b)()()")
# Titles whose words run together in the PDF.
TITLES = {"Am Iready to start a new relationship?": "Am I Ready to Start a New Relationship?"}
HEBREW = re.compile(r"[\u0590-\u05ff]+(?:[ /]+[\u0590-\u05ff]+)*")
# What the title block may hold besides the title.
BYLINE = re.compile(r"^(by\s+)?severin aequus( and .{2,30})?$", re.I)
# A year; the childhood chapters give his age instead.
YEAR = re.compile(r"^(\d{4})(\s*[-–]\s*\d{4})?$|^\d{1,2}$")


class Node:
    def __init__(self, tag):
        self.tag, self.kids, self.index = tag, [], {}

    def walk(self):
        yield self
        for k in self.kids:
            if isinstance(k, Node):
                yield from k.walk()


class Ch:
    __slots__ = ("c", "bold", "italic", "size", "font", "x0", "x1", "y", "page", "ref")

    def __init__(self, c, span, page):
        self.c = PRIVATE.get(c["c"], c["c"])
        name = span["font"]
        self.bold = bool(span["flags"] & BOLD) or "Bold" in name
        self.italic = bool(span["flags"] & ITALIC) or "Italic" in name
        self.size, self.font, self.page, self.ref = span["size"], name, page, None
        self.x0, self.x1, self.y = c["bbox"][0], c["bbox"][2], c["origin"][1]


def read(path):
    """The PDF's tag tree, with characters as leaves; the untagged text; and
    the left and right edge of the text on each page."""
    root, loose, edges, figures = Node("Root"), [], {}, []

    def chars(block, page):
        return [Ch(c, s, page) for ln in block["lines"] for s in ln["spans"] for c in s["chars"]]

    def add(parent, blocks, page):
        for b in blocks:
            if b["type"] == 2:
                i = b["index"]
                if i not in parent.index:
                    parent.index[i] = Node(b["std"])
                    parent.kids.append(parent.index[i])
                add(parent.index[i], b.get("blocks", []), page)
            elif b["type"] == 0:
                cs = chars(b, page)
                if parent is root:
                    loose.append("".join(c.c for c in cs))
                else:
                    parent.kids.extend(cs)
                    seen.extend(c for c in cs if c.c.strip())

    with pymupdf.open(path) as pdf:
        for n, page in enumerate(pdf):
            seen = []
            add(root, page.get_text("rawdict", flags=FLAGS)["blocks"], n)
            if seen:
                edges[n] = min(c.x0 for c in seen)
        width = pdf[0].rect.width
    # The left margin is the leftmost text on the pages of the same side. The
    # right one follows from it: in the PDFs where Word drew the letters as
    # pictures, the text underneath is wider than what shows. The books have
    # mirrored margins of 43 and 65 points; elsewhere both sides are equal.
    for side in (0, 1):
        same = [e for n, e in edges.items() if n % 2 == side]
        if same:
            left = min(same)
            right = width - (65 if abs(left - 43) < 2 else 43 if abs(left - 65) < 2 else left)
            edges.update({n: (left, right) for n in edges if n % 2 == side})
    return root, loose, edges


def read_by_position(path):
    """Like read(), for a PDF without usable tags: paragraphs are told apart by
    the space between them, lists by their bullets, quotes by the bar beside
    them, headings by their font. Handles no footnotes, tables or running heads."""
    root, edges, last = Node("Root"), {}, None  # last: (node, line)
    with pymupdf.open(path) as pdf:
        for n, page in enumerate(pdf):
            bars = [d["rect"] for d in page.get_drawings() if d["rect"].width < 3 and d["rect"].height > 12]
            # Runs are sorted, not letters: the letters of "fi" can overlap.
            cs, run = [], {}
            for b in page.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
                for s in (s for ln in b.get("lines", []) for s in ln["spans"]):
                    for c in s["chars"]:
                        cs.append(Ch(c, s, n))
                        run[id(cs[-1])] = s["bbox"][0]
            lines = []
            for c in sorted(cs, key=lambda c: c.y):
                if lines and c.y - lines[-1][0].y < 4:
                    lines[-1].append(c)
                else:
                    lines.append([c])
            lines = [sorted(ln, key=lambda c: run[id(c)]) for ln in lines if any(c.c.strip() for c in ln)]
            left = min(c.x0 for ln in lines for c in ln if c.c.strip())
            edges[n] = (left, page.rect.width - left)
            for ln in lines:
                while not ln[0].c.strip():
                    ln.pop(0)
                text = "".join(c.c for c in ln).strip()
                size = max(c.size for c in ln)
                mark = re.match(r"•\s*|\d+\.\s*", text) if ln[0].x0 > left + 14 else None
                kind = "H1" if "Cormorant" in ln[0].font else "LI" if mark else \
                    "BQ" if any(r.x1 < ln[0].x0 and r.y0 < ln[0].y < r.y1 for r in bars) else "P"
                if last and not mark:
                    was, before = last
                    end = next(c for c in reversed(before) if c.c.strip())
                    if end.page == n:
                        same = ln[0].y - end.y < 1.7 * size
                    else:  # a paragraph that runs over the page
                        same = end.c not in ".!?…:\"”)"
                    if same and (kind == was.tag or was.tag == "LI"):
                        (was.kids[1] if was.tag == "LI" else was).kids.extend(ln)
                        last = (was, ln)
                        continue
                node = Node(kind)
                if mark:
                    lab, body = Node("Lbl"), Node("LBody")
                    lab.kids, body.kids = ln[:mark.end()], ln[mark.end():]
                    node.kids = [lab, body]
                    if not (last and last[0].tag == "LI"):
                        root.kids.append(Node("L"))
                    root.kids[-1].kids.append(node)
                else:
                    if text[0] == "➤":
                        ln = [c for i, c in enumerate(ln) if i == 0 or c.c.strip() or ln[i - 1].c.strip() and ln[i - 1].c != "➤"]
                        gap = Ch({"c": " ", "bbox": (ln[0].x1, 0, ln[0].x1, 0), "origin": (0, ln[0].y)}, {"font": ln[1].font, "flags": 0, "size": size}, n)
                        ln.insert(1, gap)
                    node.kids = ln
                    root.kids.append(node)
                last = (node, ln)
    return root, [], edges


class Block:
    """One paragraph, heading, list item or note."""

    def __init__(self, tag, chars):
        self.tag, self.chars = tag, chars
        self.cls = []

    @property
    def text(self):
        return re.sub(r"\s+", " ", "".join(c.c for c in self.chars if not c.ref)).strip()


class Essay:
    def __init__(self, path, title):
        self.path, self.title = Path(path), title
        self.root, self.loose, self.edges = (read_by_position if self.path.stem in BY_POSITION else read)(path)
        self.notes, self.breaks, self.sup = {}, [], []
        self.items = []  # ("block", Block) | ("list", ...) | ("table", ...)
        self.last = None
        for k in self.root.kids:
            self.take(k)

    # ------------------------------------------------ tags -> blocks
    def flat(self, node, out=None):
        """The characters of a paragraph, with footnotes lifted out."""
        out = [] if out is None else out
        for k in node.kids:
            if isinstance(k, Ch):
                out.append(k)
            elif k.tag == "Note":
                self.note(k)
            else:
                self.flat(k, out)
        return out

    def note(self, node):
        paras = []
        inner = [n for n in node.kids if isinstance(n, Node) and n.tag in ("P", "L")]
        if inner:
            lead = [c for k in node.kids if k not in inner for c in ([k] if isinstance(k, Ch) else self.flat(k))]
            for i, n in enumerate(inner):
                paras.append((lead if i == 0 else []) + self.flat(n))
        else:
            paras.append(self.flat(node))
        paras = [p for p in paras if "".join(c.c for c in p).strip()]
        if not paras:
            return
        m = re.match(r"\s*(\d+)\s*", "".join(c.c for c in paras[0]))
        if self.last and not (m and int(m.group(1)) == int(self.last) + 1):
            # A note that runs on from an earlier page.
            before = self.notes[self.last]
            if before[-1].text[-1] not in ".!?…:\"”)":
                before[-1].chars.extend(paras.pop(0))
            before.extend(Block("P", p) for p in paras)
            return
        paras[0] = paras[0][m.end():]
        self.last = m.group(1)
        self.notes.setdefault(self.last, []).extend(Block("P", p) for p in paras)

    def take(self, node):
        t = node.tag
        if t in ("P", "BQ", "H1", "H2", "H3", "H4", "H5", "H6"):
            inner = [k for k in node.kids if isinstance(k, Node) and k.tag in ("L", "Table")]
            self.items.append(("block", Block(t, self.flat(node))))
            for k in inner:
                self.take(k)
        elif t == "L":
            self.items.append(("list", self.lines(node)))
        elif t == "Table":
            rows = [n for n in node.walk() if n.tag == "TR"]
            self.items.append(("table", [[(c.tag, [Block("P", p) for p in self.cell(c)]) for c in r.kids if isinstance(c, Node)] for r in rows]))
        elif t == "Note":
            self.note(node)
        else:
            loose = [k for k in node.kids if isinstance(k, Ch)]
            if "".join(c.c for c in loose).strip():
                self.items.append(("block", Block("P", loose)))
            for k in node.kids:
                if isinstance(k, Node):
                    self.take(k)

    def cell(self, node):
        inner = [n for n in node.kids if isinstance(n, Node) and n.tag == "P"]
        return [self.flat(n) for n in inner] if inner else [self.flat(node)]

    def lines(self, node):
        """List items as (label, Block, nested items)."""
        out = []
        for li in (k for k in node.kids if isinstance(k, Node)):
            if li.tag == "L":
                sub = self.lines(li)
                if out:
                    out[-1][2].extend(sub)
                else:
                    out.extend(sub)
                continue
            label, body, nested = [], [], []
            for k in li.kids:
                if isinstance(k, Ch):
                    body.append(k)
                elif k.tag == "Lbl":
                    label += self.flat(k)
                else:
                    for sub in [n for n in k.kids if isinstance(n, Node) and n.tag == "L"]:
                        nested += self.lines(sub)
                        k.kids.remove(sub)
                    body += self.flat(k)
            lab = "".join(c.c for c in label).strip()
            if not lab:
                s = "".join(c.c for c in body)
                m = LABEL.match(s) or re.match(r"^\s*[" + re.escape(BULLETS) + r"]\s+", s)
                if m:
                    lab, body = m.group(0).strip(), body[m.end():]
            # Some items hold several bullets under one tag.
            parts = [[]]
            for c in body:
                if c.c == "•":
                    parts.append([])
                else:
                    parts[-1].append(c)
            parts = [q for q in parts if "".join(c.c for c in q).strip()] or [[]]
            out += [(lab, Block("LI", q), nested if q is parts[-1] else []) for q in parts]
        return out

    # ------------------------------------------------ characters -> HTML
    def edge(self, ch):
        return self.edges[ch.page]

    def inline(self, block, breaks=True, plain=()):
        """The paragraph's HTML. A line that ends early, although the next
        word would have fit, was broken on purpose: that break is kept."""
        cs = block.chars
        ink = [c for c in cs if c.c.strip()]
        if not ink:
            return ""
        body = sorted(c.size for c in ink)[len(ink) // 2]
        out = []  # (text, bold, italic, sup)
        prev = None
        for i, c in enumerate(cs):
            if prev is not None and (c.page != prev.page or (abs(c.y - prev.y) > 0.6 * body and c.x0 < prev.x1 - body)
                                     or (c.y - prev.y > 0.9 * body and min(c.size, prev.size) > 0.9 * body)):
                # New line.
                end = next((p for p in reversed(cs[:i]) if p.c.strip()), None)
                word = []
                for w in cs[i:]:
                    if not w.c.strip():
                        if word:
                            break
                        continue
                    word.append(w)
                # A run of lines that all start with the same word is a list, even
                # where a line is full or the page turns.
                first = re.match(r"\w+", block.text)
                series = first and "".join(w.c for w in word) == first.group(0) and sum(o[0] == "\n" for o in out) >= 3
                if breaks and end and series:
                    out.append(("\n", False, False, False))
                elif breaks and end and word and c.page == end.page:
                    # Where the letters are pictures, only the space after the
                    # last word sits where the line really ends.
                    tail = [p for p in cs[:i][::-1][:4] if not p.c.strip() and abs(p.y - end.y) < 1]
                    stop = min([end.x1] + [p.x0 for p in tail])
                    room = self.edge(end)[1] - stop
                    need = word[-1].x1 - word[0].x0 + 0.3 * body
                    level = next((p for p in reversed(cs[:i]) if p.c.strip() and p.size > 0.9 * body), end)
                    leap = (word[0].y - level.y) / body if word[0].page == level.page else 0
                    ended = end.c in ".!?…:\"”"
                    # Wrapped lines end in a space or a hyphen.
                    hard = cs[i - 1].c not in " \u00a0-–—\u00ad" and room > need + 0.6 * body
                    hard = hard or (ended and room > need + 1.2 * body)
                    new = ended and leap > 1.9
                    if hard or new:
                        out.append(("\n\n" if new else "\n", False, False, False))
                        self.breaks.append((round(leap, 1), "PARA" if new else "line", round((room - need) / body, 1), block.text[:30], "".join(p.c for p in cs[max(0, i - 30):i]).strip(), "".join(w.c for w in word)))
                if breaks and out and out[-1][0] not in (" ", "\n", "\n\n", "-", "—", "–", "/", "\u00ad") and c.c != " ":
                    out.append((" ", c.bold and prev.bold, c.italic and prev.italic, False))
            sup = c.size < 0.72 * body and c.c.strip() and self.raised(c, cs, i, body)
            out.append((c.c, c.bold, c.italic, bool(sup)))
            prev = c
        return self.markup(out, plain)

    @staticmethod
    def raised(c, cs, i, body):
        """Small and above the line: a footnote mark or an exponent."""
        near = [o for o in cs[max(0, i - 12):i + 12] if o.page == c.page and o.size > 0.9 * body and abs(o.y - c.y) < body]
        return any(o.y - c.y > 0.15 * body for o in near) or not near

    def markup(self, out, plain):
        # Spaces take the style of the text around them, so that bold and
        # italic runs aren't chopped up.
        text = [list(t) for t in out if t[0] != "\u00ad"]
        for i, t in enumerate(text):
            if t[0].isspace() and "\n" not in t[0]:
                t[0] = " "
                a = next((x for x in reversed(text[:i]) if x[0].strip()), None)
                b = next((x for x in text[i:] if x[0].strip()), None)
                t[1], t[2] = bool(a and b and a[1] and b[1]), bool(a and b and a[2] and b[2])
                t[3] = False
        if "strong" in plain:
            for t in text:
                t[1] = False
        runs = []
        for ch, *st in text:
            if runs and runs[-1][1] == st:
                runs[-1][0] += ch
            else:
                runs.append([ch, st])
        # Close and open tags in a fixed order: strong outside em outside sup.
        s, on = "", (False, False)
        for txt, (b, i, sup) in runs:
            if (b, i) != on:
                s += ("</em>" if on[1] else "") + ("</strong>" if on[0] else "") + ("<strong>" if b else "") + ("<em>" if i else "")
                on = (b, i)
            t = html.escape(txt, quote=False)
            if sup:
                n = txt.strip()
                if n in self.notes:
                    self.sup.append(n)
                    first = self.sup.count(n) == 1
                    t = f'<sup class="note-ref"><a href="#note-{n}"' + (f' id="ref-{n}"' if first else "") + f' aria-label="Note {n}">{n}</a></sup>'
                else:
                    t = f"<sup>{t}</sup>"
            s += t
        s += ("</em>" if on[1] else "") + ("</strong>" if on[0] else "")
        s = re.sub(r" +", " ", s)
        s = re.sub(r" ?\n\n ?", PARA, s)
        s = re.sub(r" ?\n ?", "<br>\n", s)
        # A space on the wrong side of a footnote mark.
        s = re.sub(r" (<sup class=.*?</sup>)(?=\w)", r"\1 ", s)
        s = re.sub(r"(<br>\s*)+((</\w+>)*)$", r"\2", s.strip())
        s = re.sub(r"^((<\w+>)*)(<br>\s*)+", r"\1", s)
        s = re.sub(r"<(strong|em)>(\s*)</\1>", r"\2", s)
        s = re.sub(r"</(strong|em)>(\s*)<\1>", r"\2", s)
        s = re.sub(r"\s+((</\w+>)*)$", r"\1", s)
        s = SPLIT.sub(lambda m: (m.group(1) or "") + (m.group(2) or ""), s)
        # Hebrew reads right to left; without the mark, "ש = 300" turns around.
        s = HEBREW.sub(lambda m: f'<span lang="he" dir="rtl">{m.group(0)}</span>', s)
        return s.strip()

    def heading(self, block):
        """Small capitals are capitals of a smaller size: give them back their
        lower case."""
        cs = [c for c in block.chars]
        big = max((c.size for c in cs if c.c.strip()), default=0)
        small = [c for c in cs if c.c.isalpha() and c.size < 0.92 * big]
        if small:
            for c in cs:
                if c.size < 0.92 * big:
                    c.c = c.c.lower()
            # "T he H ouse": spaces that Word left inside words.
            keep = []
            for i, c in enumerate(cs):
                if c.c == " " and 0 < i < len(cs) - 1 and cs[i - 1].c.isupper() and cs[i + 1].c.islower() \
                        and (i == 1 or not cs[i - 2].c.isalpha()) and cs[i - 1].size > cs[i + 1].size:
                    continue
                keep.append(c)
            block.chars = keep
        return block

    def heading_html(self, block):
        s = self.inline(self.heading(block), breaks=False, plain=("strong",))
        return re.sub(r" (?=[’'][A-Za-z ]|[!?]$|-\w)|(?<=Consort) (?=ing)", "", s)

    # ------------------------------------------------ layout on the page
    def place(self, block):
        """center, right or indent, from where the lines sit."""
        rows = {}
        for c in block.chars:
            if c.c.strip() and not (c.size < 7.5):
                rows.setdefault((c.page, round(c.y / 3)), []).append(c)
        if not rows:
            return None
        mids, lefts, rights = [], [], []
        for (page, _), r in rows.items():
            l, rr = self.edges[page]
            a, b = min(c.x0 for c in r), max(c.x1 for c in r)
            mids.append(abs((a + b) / 2 - (l + rr) / 2))
            lefts.append(a - l)
            rights.append(rr - b)
        wide = min(self.edges[p][1] - self.edges[p][0] for p, _ in rows)
        if max(mids) < 7 and min(lefts) > 12 and (len(rows) == 1 or max(lefts) - min(lefts) > 4 or min(lefts) > 0.2 * wide):
            return "center"
        if max(rights) < 6 and min(lefts) > 0.35 * wide:
            return "right"
        if min(lefts) > 14:
            return "indent"
        return None

    def gap(self, a, b):
        """Space between two paragraphs in lines, or None across a page."""
        x = [c for c in a.chars if c.c.strip()]
        y = [c for c in b.chars if c.c.strip()]
        if not x or not y or x[-1].page != y[0].page:
            return None
        return (y[0].y - x[-1].y) / max(x[-1].size, y[0].size)


# ---------------------------------------------------------------- one essay
def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", s)


def list_html(items, essay):
    kinds = {"ol" if re.match(r"^\(?\w+[.)]$", lab) and lab.strip("().") not in BULLETS else "ul" for lab, _, _ in items}
    tag = "ol" if kinds == {"ol"} else "ul"
    attr = ""
    if tag == "ol":
        first = items[0][0].strip("().")
        if first.isdigit():
            attr = f' start="{first}"' if first != "1" else ""
        else:
            t = "a" if first.islower() else "A"
            if first in ("i", "I") and (len(items) == 1 or items[1][0].strip("().").lower() == "ii"):
                t = first
            n = 1 if t in "iI" else ord(first.lower()[0]) - 96
            attr = f' type="{t}"' + (f' start="{n}"' if n != 1 else "")
    s = f"<{tag}{attr}>\n"
    for _, block, nested in items:
        s += f"<li>{essay.inline(block)}" + ("\n" + list_html(nested, essay) if nested else "") + "</li>\n"
    return s + f"</{tag}>"


def bullets(s):
    """A paragraph with typed bullets as a list, or None."""
    if not re.match(r"[•▪◦]|o(?=[A-Z][a-z])", s):
        return None
    items = [x[1:].strip() for x in re.split(r"(?:<br>)?\s+(?=[•▪◦])", s)]
    return "<ul>\n" + "".join(f"<li>{x}</li>\n" for x in items) + "</ul>"


def numbered(out):
    """Paragraphs with typed numbers (1. 2. 3.) as lists like all the others.
    A paragraph without a number belongs to the item above it when it is
    indented, or when the next number comes within a few paragraphs."""
    item = re.compile(r"<p[^>]*>(\d+)\. (.*)</p>", re.S)
    new, i = [], 0

    def goes_on(j, n):
        for x in out[j:j + 5]:
            m = item.fullmatch(x)
            if m or not x.startswith("<p"):
                return bool(m) and int(m.group(1)) == n
        return False

    while i < len(out):
        items, j = [], i
        while j < len(out):
            m = item.fullmatch(out[j])
            if m and int(m.group(1)) == len(items) + 1:
                items.append([m.group(2)])
            elif items and not m and (re.match(r'<p class="indent', out[j]) or goes_on(j, len(items) + 1)):
                items[-1].append(re.sub(r"^<p[^>]*>|</p>$", "", out[j]))
            else:
                break
            j += 1
        if len(items) > 1:
            new.append("<ol>\n" + "".join("<li>" + (x[0] if len(x) == 1 else "".join(f"<p>{y}</p>" for y in x)) + "</li>\n" for x in items) + "</ol>")
            i = j
        else:
            new.append(out[i])
            i += 1
    return new


def pictures(path):
    """Save the PDF's figures in assets/img/essays; return where each one
    sits (page, height) and its HTML."""
    out = []
    with pymupdf.open(path) as pdf:
        for n, page in enumerate(pdf):
            for im in page.get_image_info(xrefs=True):
                x0, y0, x1, y1 = im["bbox"]
                if x1 - x0 < 60 or y1 - y0 < 60:
                    continue  # letters drawn as pictures
                pix = pymupdf.Pixmap(pdf, im["xref"])
                if pix.colorspace.n > 3:
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                name = f"assets/img/essays/{path.stem}-{len(out) + 1}"
                data = pdf.extract_image(im["xref"])
                dest = Path(name + (".jpg" if data["ext"] in ("jpg", "jpeg") else ".png"))
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.suffix == ".jpg":
                    dest.write_bytes(data["image"])
                else:
                    pix.save(dest)
                alt = html.escape(FIGURES[path.stem][len(out)])
                out.append(((n, y0), f'<figure><img src="/{dest}" width="{pix.width}" height="{pix.height}" alt="{alt}" loading="lazy"></figure>'))
    return out


def heads_essay(items, k):
    """Is this the title of an essay: a heading with a year or the author below?"""
    kind, b = items[k]
    if kind != "block" or b.tag not in ("H1", "H2"):
        return False
    below = next((x for x in items[k + 1:] if x[0] != "block" or x[1].text), None)
    return bool(below and below[0] == "block" and (YEAR.match(below[1].text) or BYLINE.match(below[1].text)))


def essay_head(block):
    """The title block of a further essay in the same PDF, as the layout prints the first."""
    title, *lines = block
    by = " ~&nbsp;".join(html.escape(x) for x in sorted(lines, key=lambda x: bool(YEAR.match(x))))
    return f'<header class="essay-head">\n<h1>{title}</h1>\n<p class="essay-by">{by}</p>\n</header>'


def convert(path, title):
    e = Essay(path, title)
    figures = pictures(path)
    items = [i for i in e.items]
    front = {}

    # The title block: title, year, name. The layout prints these. The title is
    # the one the essay prints, not the site's name for the entry, which may
    # stand for several essays in one PDF.
    t, k = norm(title), 0
    taken, printed = [], []
    for k, (kind, b) in enumerate(items):
        if kind != "block":
            break
        words = b.text
        if not words:
            continue
        w = norm(words)
        if len(w) > 3 and (w in t or SequenceMatcher(None, w, t).ratio() > 0.8 or (t in w and b.tag.startswith("H"))
                           or not printed and heads_essay(items, k)):
            words = html.unescape(re.sub(r"<[^>]+>", "", e.heading_html(b)))
            printed.append(TITLES.get(words, words))
        elif YEAR.match(words):
            front["year"] = words
        elif BYLINE.match(words):
            if BYLINE.match(words).group(2):
                front["by"] = words
        else:
            break
        taken.append(k)
    rest = items[k:] if taken else items
    if printed:
        front["title"] = " - ".join(printed)

    chat, quotes = path.stem in CHATS, [norm(q) for q in QUOTES.get(path.stem, [])]
    if chat:
        front["styles"] = ["llm-chat"]
    quoted = False  # the last thing written is a quotation from QUOTES
    out, prev, prev_tight, blank = [], None, False, False
    under = None  # the title of a further essay, until its year and author are read
    for i, (kind, b) in enumerate(rest):
        if kind == "block":
            words = b.text
            if words and under:
                if YEAR.match(words) or BYLINE.match(words):
                    under.append(words)
                    continue
                out.append(essay_head(under))
                prev, prev_tight, blank, under = None, False, False, None
            if not words:
                blank = True
                continue
            top = next(c for c in b.chars if c.c.strip())
            while figures and figures[0][0] < (top.page, top.y):
                out.append(figures.pop(0)[1])
                prev, prev_tight, blank = None, False, False
            if heads_essay(rest, i):
                under = [e.heading_html(b)]
                continue
            if b.tag.startswith("H"):
                level = {"H1": 2, "H2": 2, "H3": 3}.get(b.tag, 4)
                out.append(f"<h{level}>{e.heading_html(b)}</h{level}>")
                prev, prev_tight, blank = None, False, False
                continue
            if re.fullmatch(r"[*\s]{3,}|[-–—_\s]{3,}", words):
                out.append("<hr>")
                prev, prev_tight, blank = None, False, False
                continue
            if b.tag == "BQ":
                out.append("<blockquote>" + "".join(f"<p>{x.strip()}</p>" for x in e.inline(b).split(PARA)) + "</blockquote>")
                prev, prev_tight, blank = None, False, False
                continue
            hit = next((q for q in quotes if norm(words).startswith(q)), None)
            if hit or quoted and re.match(r"[-–—]{1,2} ?\S.{,40}$", words):
                if hit:
                    quotes.remove(hit)
                body = f'<p{"" if hit else ' class="tight"'}>{e.inline(b)}</p>'
                if quoted:
                    out[-1] = out[-1].replace("</blockquote>", body + "</blockquote>")
                else:
                    out.append(f"<blockquote>{body}</blockquote>")
                prev, prev_tight, blank, quoted = None, False, False, True
                continue
            quoted = False
            cls = []
            where = e.place(b)
            if where:
                cls.append(where)
            g = e.gap(prev, b) if prev else 9
            tight = not blank and prev is not None and (prev_tight if g is None else g < 1.65)
            if tight:
                cls.append("tight")
            s = e.inline(b)
            if chat:
                m = SPEAKER.match(s)
                if m:
                    out.append(f'<p class="speaker">{m.group(1)}</p>')
                    s = ("" if m.group(2) else "<strong>") + s[m.end():]
                    cls = []
                if ARROW.match(s):
                    text = re.sub(r"</?strong>", "", s[ARROW.match(s).end():])
                    out.append(f'<p class="arrow">➤ {text}</p>')
                    s = ""
                elif WHOLE.fullmatch(re.sub(r"<[^>]+>", "", s)):
                    out.append(f"<blockquote><p>{s}</p></blockquote>")
                    s = ""
                if not s:
                    prev, prev_tight, blank = None, False, False
            if s:
                attr = f' class="{" ".join(cls)}"' if cls else ""
                for x in filter(None, (x.strip() for x in s.split(PARA))):
                    typed = bullets(x)
                    # Lines that stay close together are one list.
                    if typed and tight and out[-1].endswith("</li>\n</ul>"):
                        if x[0] == "o":  # a second level
                            out[-1] = out[-1][:-len("</li>\n</ul>")] + "\n" + typed + "</li>\n</ul>"
                        else:
                            out[-1] = out[-1][:-len("</ul>")] + typed[len("<ul>\n"):]
                    else:
                        out.append(typed or f"<p{attr}>{x}</p>")
                prev, prev_tight, blank = b, tight, False
        elif kind == "list":
            quoted = False
            its = [i for i in b if i[1].text or i[2]]
            if its:
                out.append(list_html(its, e))
            prev, prev_tight, blank = None, False, False
        elif kind == "table":
            rows = []
            for r in b:
                cells = ""
                for tag, paras in r:
                    s = "<br>".join(x for x in (e.inline(p, breaks=False) for p in paras) if x)
                    s = re.sub(r"(?<=\w)/(?=\w)", "/<wbr>", s)  # lets a narrow column wrap
                    cells += f"<{tag.lower()}>{s}</{tag.lower()}>"
                if re.sub(r"<[^>]+>", "", cells).strip():
                    rows.append(f"<tr>{cells}</tr>")
            # Empty cells carry no tags; put them back, so forms keep their boxes.
            wide = max((x.count("</td>") + x.count("</th>") for x in rows), default=0)
            rows = [x.replace("</tr>", "<td></td>" * (wide - x.count("</td>") - x.count("</th>")) + "</tr>") for x in rows]
            out.append('<div class="table"><table>\n' + "\n".join(rows) + "\n</table></div>")
            prev, prev_tight, blank = None, False, False
    out = numbered(out) + [f for _, f in figures]
    if quotes:
        sys.exit(f"{path}: quotation not found: {quotes}")
    if e.notes:
        s = '<section class="notes" aria-labelledby="notes">\n<h2 id="notes">Notes</h2>\n<ol>\n'
        for n, paras in e.notes.items():
            ps = [e.inline(p) for p in paras]
            back = f' <a class="note-back" href="#ref-{n}" aria-label="Back to the text">↩</a>' if n in e.sup else ""
            body = "".join(bullets(x) or f"<p>{x}{back if i == len(ps) - 1 else ''}</p>" for i, x in enumerate(ps))
            body = body.replace(PARA, "</p><p>")
            if back not in body:
                body += f"<p>{back.strip()}</p>"
            s += f'<li id="note-{n}" value="{n}">{body}</li>\n'
        out.append(s + "</ol>\n</section>")
    return e, front, "\n".join(out)


# ---------------------------------------------------------------- the site
def listed(site):
    """Every essay the site lists: path, title, and its list page."""
    pages = {}
    for f in sorted(Path(site).glob("*/index.html")):
        for coll, base, title in ENTRY.findall(f.read_text()):
            pages[Path(f"_{coll}/{html.unescape(base)}.pdf")] = (html.unescape(title).strip(), f"/{f.parent.name}/")
    fronts = {}
    for f in Path(".").glob("_*/index.html"):
        m = re.match(r"---\n(.*?)\n---", f.read_text(), re.S)
        d = yaml.safe_load(m.group(1))
        fronts[d.get("permalink", f"/{f.parent.name[1:]}/")] = d
    return pages, fronts


def main(site, only, report):
    pages, fronts = listed(site)
    for pdf, (title, page) in sorted(pages.items()):
        if only and pdf.stem not in only:
            continue
        e, front, body = convert(pdf, title)
        if "{{" in body or "{%" in body:
            sys.exit(f"{pdf}: the text holds Liquid tags")
        lp = fronts[page]
        head = {"layout": "essay", "title": front.get("title", title), "base": pdf.stem, "pdf": f"/{pdf.parent.name[1:]}/{pdf.name}",
                "list": page, "list_title": lp.get("nav_title") or lp["title"], "theme": lp["theme"],
                "image": lp["image"], "image_alt": lp["image_alt"]}
        head.update({k: front[k] for k in ("by", "year", "styles") if k in front})
        text = "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in head.items()) + "---\n" + body + "\n"
        pdf.with_suffix(".html").write_text(text)
        orphans = [n for n in e.notes if n not in e.sup]
        print(f"{pdf.stem}: {len(body)} characters, {len(e.notes)} notes"
              + (f", NOTES WITHOUT A MARK {orphans}" if orphans else "")
              + (f", listed as {title!r}, titled {front['title']!r}" if front.get("title", title) != title else "")
              + ("" if "year" in front else ", no year"))
        if report:
            for t in e.loose:
                if t.strip():
                    print("   left out:", re.sub(r"\s+", " ", t).strip()[:150])
            for b in e.breaks:
                print("   break:", b)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--report"]
    if not a:
        sys.exit(__doc__)
    main(a[0], set(a[1:]), "--report" in sys.argv)
