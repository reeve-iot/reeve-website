# Reeve website

Product website for Reeve, served at https://reeve-iot.dev.

Plain static HTML, no server-side code:

- `index.html` is the home page, edited by hand.
- `privacy/` is the privacy policy of the Android app and the website, edited by hand. The app and its Google Play
  listing link to it, so the address must not change.
- `docs/` is the documentation, generated from the Markdown in the Reeve repository. Do not edit it by hand.
- `assets/` holds the documentation stylesheet and script (navigation and search), and under `assets/screenshots/`
  the home-page captures that the Reeve README does not use.
- `sitemap.xml` and `robots.txt` are for search engines. The generator writes them next to `index.html`, together with the
  documentation; the sitemap lists the home page and every documentation page.
- `tools/` holds the generator and its templates.
- `favicon.svg` is the browser tab icon.
- `CNAME` names the domain for GitHub Pages, and `.nojekyll` makes Pages serve the files as they are.

## Rebuild the documentation

The Markdown under `docs/` in the Reeve repository is the source. The generator renders every page into the
site layout, maps links between pages, sends links to source files to GitHub and reports links whose page or
heading does not exist. It also rewrites `sitemap.xml` and `robots.txt` at the site root; the sitemap has no dates, so
a rebuild of unchanged input gives identical files. The site origin is the `SITE_ORIGIN` constant in the generator.

```bash
pip install markdown-it-py
python3 tools/build_docs.py ../reeve
```

The architecture decision records are a development artifact and are not published: the generator skips
`docs/adr/`, drops every link to a record (a relative link, or an absolute one whose path runs through
`docs/adr/`, as in a citation of another repository's record) together with the words that only introduce it,
and reports a page that still mentions one in any spelling, also across a line break (an `ADR` with or without
its number, a decision record, a `docs/adr` path, a record's file name). Every reported problem makes the
generator exit non-zero. The pages are still written, so the problem can be looked at in place; a build that
exits non-zero is not committed. A sentence the generic rule cannot shorten cleanly gets an exact
rewrite in `SOURCE_EDITS`; a rewrite whose source text no longer matches is reported.

The argument is a Reeve checkout, normally on `main`. The menus are the lists `GUIDE_NAV` and
`TECHNICAL_NAV` in `tools/build_docs.py`; a new Markdown page is reported until it is added there. The page frame is
`tools/templates/page.html`, and the start pages of the two parts are `landing.html` and `technical.html` beside it.

The generator's unit tests use the standard library next to the same `markdown-it-py`:

```bash
python3 -m unittest discover -s tools
```

## Preview locally

```bash
python3 -m http.server 8765
```

Then open http://127.0.0.1:8765/.
