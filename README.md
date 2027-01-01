# severinaequus.github.io

Source for [scientific-illuminism.org](https://scientific-illuminism.org/), the publications site of Severin Aequus. It's a GitHub Pages site built with Jekyll. GitHub runs the build every time `main` is pushed.

## Layout

| Path | What it is |
| --- | --- |
| `_home/`, `_books/`, `_media/`, `_occult/`, `_extra/`, `_other/`, `_bio/`, `_youtube/` | The subpages. Each one is a Jekyll collection: a directory named `_<name>` with an `index.html`, published at `/<name>/` (the home page at `/`). There are two exceptions. The Relationship page lives in `_extra/` and is published at `/relationships/`, and the Selected Chapters page lives in `_media/` and is published at `/selections/`. Their essays stay at `/extra/` and `/media/`. The old page addresses, `/extra/` and `/media/`, redirect. |
| `_layouts/default.html` | The frame around every page: the header and menu, the license footer, the page-transition veil, and the page's theme. |
| `_layouts/list.html` | The shared layout for list subpages (Selected Chapters, Occult, Relationship, Other, Autobiography). |
| `_includes/` | Page decorations (the Relationship page's hearts and unicorn, the Autobiography page's embers) and the 3D spine of Liber Luminis on the home page. |
| `_includes/meta.html` | Everything in each page's `<head>` that describes it: title, description (the page's `summary:`), canonical https address, link-preview picture (`image:`, `image_alt:`), and schema.org structured data for the site, the author, the page and the two books. |
| `_includes/list-records.html` | Collects a list page's entries; shared by `_layouts/list.html` and `llms.txt`. |
| `_data/occult.yml`, `_data/other.yml` | Which essays in `_extra/` are listed on the Occult and Other pages instead of the Relationship page. |
| `_data/videos.yml` | The YouTube videos on the YouTube page (`/youtube/`): the interview first, then oldest to newest. Add a video there when one is posted. |
| `_data/summaries.yml`, `_data/titles.yml` | The one- or two-sentence summary under each essay, and the titles a file name can't carry ("FIGHT!"). Both also go into the PDFs, the structured data and `llms.txt`. |
| `_data/books.yml` | The two books' facts for the structured data and `llms.txt`; the home and Books pages say them in their own words. |
| `assets/js/videos.js` | The YouTube page: a thumbnail turns into the YouTube player when clicked. |
| `assets/js/entry-list.js` | Browser-side behavior for list subpages: the filter box, copy-link buttons, and the Listen/Watch players. |
| `assets/js/site.js` | Behavior on every page: the fade between pages, the home page candle, the unicorn. |
| `assets/css/site.css` | The whole look: one theme per page (`home`, `media`, `occult`, `love`, `other`, `athanore`, `video`), list entries, players, and the home page. |
| `assets/img/shelf/`, `tools/slice_bookshelf.py` | The home page bookshelf: one picture cut by the script into a base and one image per book, so each book can hop on hover. A new picture needs the script's book boxes measured again, and its CSS output pasted into `site.css`. |
| `assets/img/` | Book covers, the candle, and the Liber Luminis spine. |
| `sitemap.xml`, `robots.txt`, `llms.txt` | For crawlers and AI tools, not linked in any page's visible text (every page's `<head>` points to `llms.txt`): every page and essay; the sitemap's address; the site described in plain text with each essay's summary. All three are built from the same data as the pages. |
| `assets/img/og/`, `tools/make_previews.py` | The 1200x630 link-preview pictures (Facebook and others), one per page. Run the script again after changing a source picture. |
| `tools/pdf_metadata.py` | Copies each essay's title (as its list page shows it), author and summary into its PDF. Run it on a built site after adding or retitling an essay; `--check` lists what differs. |
| `player.html` | Redirects to the home page. It used to be a stand-alone media player; the list pages play media inline now. |
| `deploy.ps1` | Copies an essay's documents into its subpage directory and uploads its media to that subpage's GitHub release (see below). Not published to the site. |
| `TODO.md` | Improvements we've tabled. Not published to the site. |

## Subpages

Each subpage's `index.html` starts with front matter like this:

```yaml
---
title: Selected Chapters    # page title
nav_title: Chapters         # menu label (defaults to title)
nav_order: 3                # position in the menu; leave out to keep the page out of the menu
permalink: /selections/     # URL
redirect_from: /media/      # an old address that should still work
layout: list                # only for list subpages
theme: media                # home, media, occult, love, other, athanore or video
summary: Passages from …    # one line shown under "On This Site" on the home page
---
```

To add a subpage, create its `_<name>/index.html` and add `<name>` under `collections:` in `_config.yml`. Jekyll has no way to discover collections on its own.

## List subpages

A subpage with `layout: list` lists every `.md`, `.pdf`, and `.txt` file in its directory. The list is built and sorted by title when the site is built, so it is plain HTML in the published page.

- Files that share a base name make one entry, which links only the best format: `.md` first (shown as `[Web Page]`; Jekyll renders it as a page), then `.pdf`, then `.txt`. Essays start as `.txt` and get converted later, so the older formats can stay in the directory without cluttering the list.
- Underscores in a file name show as spaces in the title.
- In the browser, the page asks the GitHub API for the release whose tag is the directory name without the `_` (`_media` → `media`). Any `.m4a` or `.mp4` in it with the same base name as an entry (ignoring case) adds a Listen or Watch button, which plays it right under the title. A subpage with no matching release simply has no video or podcast links.
- The filter box at the top matches titles. Every word typed must appear in the title.
- A list page can also set `order` (base names to list first, in that order), `titles` (a title to show instead of the file name), `noun`, `list_title` and `filter: false`. See the comment at the top of `_layouts/list.html`.

### Occult, Relationship and Other essays

All three pages list essays from `_extra/`, and their media comes from the `extra` release. `_data/occult.yml` names the essays that go on the Occult page (`/occult/`), and `_data/other.yml` those on the Other page (`/other/`); every other essay in `_extra/` is on the Relationship page (`/extra/`). To move an essay, add or remove its base name in those files. Old `/extra/#essay` links to an essay that moved are sent on to its new page.

### File naming

Use underscores, not spaces, in file names. An essay's document in the repo and its `.mp4`/`.m4a` in the release must have the same base name. A media file whose name doesn't match any document never appears.

### Publishing an essay

1. Put its document in the subpage's directory, for example `_extra/Name_Of_Essay.pdf`.
2. Upload its `.mp4` and/or `.m4a` to the release with the same tag (`extra`). Releases hold only media. Documents live in the repo.
3. Commit and push.

`deploy.ps1` does steps 1 and 2 for `media` and `extra`. It finds the essay's files in the writing folders and changes spaces to underscores. It copies the documents into the subpage's directory and uploads the media to the release. You still commit and push.

```powershell
./deploy.ps1 "Name Of Essay"
```

## Linking to a single essay

Every entry gets a URL fragment built from its file name:

```
https://scientific-illuminism.org/relationships/#name-of-essay
```

Opening that link scrolls to the essay, clearing the filter if it was hiding it. The copy icon next to each title copies that link.

Because the link comes from the file name, **renaming a file breaks any links already shared to it.**
