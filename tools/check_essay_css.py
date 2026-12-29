#!/usr/bin/env python3
"""Check that the special essay stylesheets only add to the common one.

    check_essay_css.py <built site>

For every essay page that names extra stylesheets (styles: in its front
matter), finds each element those style, and fails if essay.css already sets
the same property on that element. Needs lxml and cssselect (pip).
"""
import re
import sys
from pathlib import Path

from lxml import html

CSS = Path("assets/css")


def rules(name):
    """(selector, {properties}) for every rule, also inside @media."""
    s = re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(), flags=re.S)
    s = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", r"\1", s)
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", s):
        props = {d.split(":")[0].strip() for d in body.split(";") if ":" in d}
        for one in sel.split(","):
            yield one.strip(), props


def clash(a, b):
    """The same property, or a shorthand and one of its parts."""
    return a == b or a.startswith(b + "-") or b.startswith(a + "-")


def main(site):
    common = [(re.sub(r":(target|hover)", "", s), p) for s, p in rules("essay.css")]
    pages, found = 0, set()
    for f in Path(site).rglob("*.html"):
        t = f.read_text()
        extra = [x for x in re.findall(r'href="/assets/css/([\w-]+\.css)"', t) if x not in ("site.css", "essay.css")]
        if not extra or 'class="essay"' not in t:
            continue
        pages += 1
        doc = html.fromstring(t)
        base = [(s, p, set(doc.cssselect(s))) for s, p in common]
        for name in extra:
            for sel, props in rules(name):
                for el in doc.cssselect(sel):
                    for s, p, els in base:
                        if el in els:
                            found |= {f"{name}: {sel} sets {a}; essay.css: {s} sets {b}" for a in props for b in p if clash(a, b)}
    print("\n".join(sorted(found)) or f"{pages} pages with extra stylesheets, nothing set twice")
    return bool(found)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
