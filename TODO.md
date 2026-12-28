# TODO

Improvements we've tabled. Not published to the site.

## Content

- **Subpages from Quora answers.** Build subpages from the downloaded Quora answer history, grouped by topic (philosophy, relationships, science, …).
- **Bring the Medium essays home.** Check which Medium essays aren't on this site yet and add them.
- **Bio in `deploy.ps1`.** The script only knows the `media` and `extra` writing folders.

## Finding things

- **Make browsing rewarding (the priority).** Most visitors browse and will never search. A newcomer has no idea what they've stumbled into, and sorting by topic is obvious and mechanical rather than helpful.
  - Agreed: open with provocative claims from the essays to react to, not questions about preferences.
  - Direction: show visitors how to get better at making something, with the essays as the lessons. First find out what they want to build: a logical argument, an experiment, their Will, a better society, a better self. (Proposed sixth: a relationship.) We build the scaffolding; Severin writes new material for the gaps.
  - Agreed: after an essay, offer ways on around it. "The other side" often isn't written, because most essays oppose a view readers already hold, so another option than "read more" is needed.
  - Agreed: finish with an optional custom essay. The site writes a prompt from the visitor's answers, and they copy and paste it into the AI Guru notebook under their own Google account. No API key and no cost to Severin; labeled as AI work with no warranty.
  - Agreed: each path ends with "send Severin what you built."
- **Read essays inside the site.** Built 2026-12-28: every essay has its own web page (`tools/essay_pages.py`), linked as "Web" on the lists, with the PDF always offered. Still to come in the redesign: ways on around each essay.
- **All of this is one complete redesign**, built in a branch over a while. Reuse the live site's data and some of its style. Meanwhile Severin teases design elements on Facebook and asks for feedback. Not started.
- **Make a linked essay obvious.** Opening a link to one essay (`/occult/#Some_Essay`) scrolls to it, but only underlines its title, which is easy to miss. Once each essay has its own page, links go there instead.
- **Search by meaning, across the whole site.** For the few visitors who need to find something. One central search over the full text of every essay, ordered by how closely each essay's central theme matches what the visitor is looking for. It replaces the title filters on the list pages.
  - An LLM may help build the index, but must not answer each search: the search itself has to be procedural.
  - Cloudflare is fine to depend on. Fallback if this doesn't work well: a box that sends the words to Google with `site:scientific-illuminism.org` added.
- **Hashtags.** Tag list entries with hashtags, with a navigable tag cloud somewhere.

## Plumbing

- **Release manifest at deploy time.** Have `deploy.ps1` write the release's file list into the repo (for example `_data/<name>.json`), so list pages know their video and podcast links when the site is built, with no GitHub API call in the browser. That API allows 60 requests per hour per visitor.

## Home page

- **Social links.** LinkTree's social icons (Instagram, Facebook, YouTube, TikTok, X, LinkedIn, GitHub, Signal, email, payment, …) aren't on the home page yet. We need their URLs.
