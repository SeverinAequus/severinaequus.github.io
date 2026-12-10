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

- **Fonts:** EB Garamond and Cormorant Garamond must be installed in
  `~/.local/share/fonts`. Only variable fonts are on Google Fonts, so make static
  instances with `fonttools varLib.instancer --update-name-table`. Cormorant at
  weight 600 gives the "Cormorant Garamond SemiBold" family that the title uses.
  This shell sets `XDG_DATA_HOME=$HOME`, so run
  `XDG_DATA_HOME=~/.local/share fc-cache -f` after installing fonts. The script
  sets that variable for soffice itself.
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
