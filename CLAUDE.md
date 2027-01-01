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
  Install all of them, even where the variable versions are installed too (this
  machine has those in `~/.local/share/fonts/windows/`). LibreOffice lists the
  variable Cormorant only as "Cormorant Garamond Light", so without the static files
  "Cormorant Garamond" shows in italics in its font box, as a missing font, and
  "Cormorant Garamond SemiBold" is silently swapped for another font. The extra
  entries in the font list are fine with the user. Restart LibreOffice after
  installing fonts.
- **Verify:** `pdffonts` should list only the Garamond fonts, apart from rare glyphs
  they lack. `pdfinfo` should give 432 x 648 pts. Look at the rendered pages.
- **Conventions chosen with the user:**
  - The title comes from the txt's first line, or from the filename when the two
    differ in wording (`TITLE_FROM_FILENAME`).
  - The date line becomes the year only, and the time line is dropped.
  - "Severin Aequus" goes under the year on every PDF.
  - All-caps lines and labeled `--- X ---` dividers use Heading 3.
  - A plain dashed divider becomes a centered `*  *  *`.
  - A `[HOST BRIEFING] … [END BRIEFING]` block is stripped.
  - Keep the `.txt` next to the `.pdf`. The list layout links the best format.
- New essays may need entries in the script's per-essay tables (missing year,
  subtitle, script formatting). Check new lead-in labels and list styles too.

## Essay PDFs from the books (`tools/book_pdfs.py`)

Every essay PDF carries "Severin Aequus" and is tagged (headings, lists, notes).
Where the text comes from, in this order (user's rule, 2026-12-28):

1. The **hardcover 1.1** books: `cut` copies the pages, headers and all.
2. The **1.2** manuscripts: `build` lays the chapter out like the hardcover, with
   the same running heads (author on odd pages, book title on even).
3. In no book yet (Addiction, both Wounded Angels; planned for *Lex Amoris*):
   `name` puts the author's name under the year.

- Don't cut pages with a plain page extractor: the whole book's tag text stays
  hidden in the file. `cut` removes it.
- The Glossary comes from Liber Umbrae 1.1 (pages 338-353), which has entries the
  Luminis one lacks. The Last Will comes from Spiritus in Athanore.
- Work on copies of the manuscripts; never edit the originals.
- Afterwards run `tools/pdf_metadata.py` on a built site, compare the text with the
  book, and look at the rendered pages.

## Essay web pages (`tools/essay_pages.py`)

Every essay PDF also has a web page: `_<collection>/<Name>.html`, made from the
PDF's own tags and shown by `_layouts/essay.html`. Don't edit these pages by hand:
the next run overwrites them. The lists link them as "Web"; the title and "Read"
still open the PDF.

After adding or changing a PDF, a title or a list:

1. Build the site to a folder outside the repo (`jekyll build --destination <dir>`).
2. `python tools/pdf_metadata.py <dir>`
3. `python tools/essay_pages.py <dir> [Name ...] --report` (needs pymupdf and pyyaml)
4. Build again and look at the pages, on a phone width too.

- `--report` lists the text left out (should be only running heads and page numbers)
  and every line break it kept.
- Pictures need alt text in the script's `FIGURES` table.
- If a page comes out in a jumbled order, the PDF's tags are scrambled (LibreOffice
  does this to some lists). Add the essay to `BY_POSITION`, and compare the result
  with the source document.
- **Uniform formatting (user's rule, 2026-12-29):** every essay page looks the same.
  `assets/css/essay.css` is the common stylesheet. A special kind of essay may add
  one of its own (`styles:` in the front matter), which only adds and never sets
  again what essay.css sets. `python tools/check_essay_css.py <built site>` checks
  that (needs lxml and cssselect). So far there is one: `llm-chat.css`.
- Titles are Cormorant Garamond bold small capitals, centered, as in the PDFs.
- **The page's title is the one the essay prints (user's rule, 2026-12-29)**, never
  the list's label. A label for several essays in one PDF ("Endgame and The Cosmic
  Equation") belongs in the list only. Each further essay in the PDF (a heading with
  a year or the author below) gets a title block of its own on the page. The script
  prints "listed as …, titled …" wherever the two differ.
- An essay that quotes an LLM conversation goes in the script's `CHATS` table: the
  speaker's name in bold italics on its own line, and an arrow (➤) in place of each
  emoji before a heading.
- A set-off quotation gets the bar at its left. In chats that is automatic; in
  other essays add its first words to `QUOTES` (not for spoken lines in a story).
- Typed numbers (1. 2. 3.) become real lists.
- The lists open the page in a new tab with `rel="opener"`, so that "Back to" can
  close it (`assets/js/essay.js`). Readers set the text width with a slider.
- `SPLIT` in the script repairs words that Word cut in two ("T he"). A new essay may
  need another entry.

## Site search (planned, not built)

Agreed direction (2026-12-27): one central search by meaning over the essays' full
text, ranked by each essay's central theme. It replaces the earlier Pagefind plan
(Pagefind matches words only) and the title filters on the list pages. See
"Finding things" in `TODO.md`. It comes second to making browsing rewarding.

- An LLM may help build the index, but must not answer each search.
- Depending on Cloudflare is fine.
- Fallback: a box that sends the words to Google with
  `site:scientific-illuminism.org` added. The user finds Google search too literal.
- The index must be rebuilt whenever essays are added or changed.
