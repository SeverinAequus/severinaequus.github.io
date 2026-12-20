#!/usr/bin/env python3
"""Make each essay PDF's own metadata agree with the site.

    python3 tools/pdf_metadata.py <built site> [--check]

Reads the list pages of a built site (jekyll build --destination <dir>) for
each PDF's title as the site shows it, and _data/summaries.yml for its
summary, then rewrites every _<collection>/<name>.pdf that the site links:

    Title    the title on the list page
    Author   Severin Aequus
    Subject  the summary
    Keywords Severin Aequus, plus the name of the page that lists it

The whole file is rewritten, not updated in place, and any XMP metadata
packet is dropped, so no older title or author stays inside it. --check
only lists the PDFs whose metadata differs. Needs pypdf and pyyaml.
"""
import html
import re
import sys
from pathlib import Path

import yaml
from pypdf import PdfReader, PdfWriter

AUTHOR = "Severin Aequus"
ENTRY = re.compile(r'<a class="entry-title" href="/([^"/]+)/([^"/]+)\.pdf"[^>]*>([^<]+)</a>')
PAGE_TITLE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)


def wanted(site):
    summaries = yaml.safe_load(Path("_data/summaries.yml").read_text())
    want = {}
    for page in sorted(Path(site).glob("*/index.html")):
        text = page.read_text()
        h1 = PAGE_TITLE.search(text)
        section = html.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip() if h1 else ""
        for coll, base, title in ENTRY.findall(text):
            path = Path(f"_{coll}/{html.unescape(base)}.pdf")
            meta = {"/Title": html.unescape(title).strip(), "/Author": AUTHOR,
                    "/Keywords": ", ".join(k for k in (AUTHOR, section) if k)}
            if summaries.get(path.stem):
                meta["/Subject"] = " ".join(summaries[path.stem].split())
            want.setdefault(path, meta)
    return want


def main(site, check=False):
    for path, meta in sorted(wanted(site).items()):
        reader = PdfReader(path)
        info = reader.metadata or {}
        if all(info.get(k) == v for k, v in meta.items()) and "/Metadata" not in reader.trailer["/Root"] \
                and b"<x:xmpmeta" not in path.read_bytes():
            continue
        print(f"{path}: {info.get('/Title')!r} / {info.get('/Author')!r} -> {meta['/Title']!r}")
        if check:
            continue
        writer = PdfWriter(clone_from=reader)
        if "/Metadata" in writer._root_object:
            del writer._root_object["/Metadata"]
        keep = {k: v for k, v in info.items() if k in ("/Creator", "/Producer", "/CreationDate", "/ModDate")}
        writer.metadata = None
        writer.add_metadata({**keep, **meta})
        # The clone holds every object, the dropped XMP packet too; write only
        # what the document still refers to.
        writer.compress_identical_objects(remove_duplicates=False, remove_unreferenced=True)
        tmp = path.with_suffix(".pdf.tmp")
        with open(tmp, "wb") as f:
            writer.write(f)
        tmp.replace(path)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 1:
        sys.exit(__doc__)
    main(args[0], check="--check" in sys.argv)
