# CLAUDE.md

## Essay PDFs (`tools/build_pdfs.py`)

`tools/build_pdfs.py` turns `_extra/<Name>.txt` essays into PDFs styled like the
Word-made ones (Addiction.pdf, Advice_For_a_15-Year-Old_Boy.pdf): 6×9 in, styles
from `Severin Aequus Books.dotx` in the repo root (gitignored; ask for it if missing).

```sh
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install python-docx pypdf
/tmp/venv/bin/python tools/build_pdfs.py . /tmp/pdfout Some_Essay Another_Essay
# check, then: cp /tmp/pdfout/*.pdf _extra/
```

- **Fonts:** EB Garamond and Cormorant Garamond must be installed. Static copies
  and their OFL licenses are in `tools/fonts/`. Install them with
  `cp tools/fonts/*.ttf ~/.local/share/fonts/ && XDG_DATA_HOME=~/.local/share fc-cache -f`.
  This shell sets `XDG_DATA_HOME=$HOME`, which hides that folder from fontconfig;
  the script sets the variable for soffice itself. The `.ttf` files are static
  instances made with `fonttools varLib.instancer --update-name-table` from the
  Google Fonts variable fonts. Cormorant at weight 600 gives the
  "Cormorant Garamond SemiBold" family that the title uses.
- **Verify:** `pdffonts` should list only the Garamond fonts, apart from rare glyphs
  they lack. `pdfinfo` should give 432 x 648 pts. Look at the rendered pages.
- **Conventions chosen with the user:**
  - The title comes from the txt's first line, or from the filename when the two
    differ in wording (`TITLE_FROM_FILENAME`).
  - The date line becomes the year only, and the time line is dropped.
  - "Severin Aequus" goes under the year on every PDF.
  - All-caps lines and labelled `--- X ---` dividers use Heading 3.
  - A plain dashed divider becomes a centred `*  *  *`.
  - A `[HOST BRIEFING] … [END BRIEFING]` block is stripped.
  - Keep the `.txt` next to the `.pdf`. The list layout links the best format.
- New essays may need entries in the script's per-essay tables (missing year,
  subtitle, script formatting). Check new lead-in labels and list styles too.

## Site search (planned, not built)

The user wants visitors to be able to search the essays' contents; we will come
back to it. Agreed direction (2026-12-20): **Pagefind** (free, open source), not
Google Programmable Search, which shows ads, only finds what Google has crawled,
and sends searches to Google.

- A `tools/` script extracts each essay's text (from the PDF, or the `.txt` where
  there is one) and feeds it to Pagefind's Node API as custom records (title,
  PDF url, section). The generated index is committed, so GitHub Pages needs no
  build changes.
- Results show the title and the matching sentence and link to the PDF. The index
  is split into chunks, so a search downloads only what it needs.
- The index must be rebuilt whenever essays are added or changed.
- Still to decide with the user: the search box goes on the home page, in the
  menu, or both.
