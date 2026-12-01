# Review Workflow

## Goal
Write in the existing Markdown drafts and present them using Hugo Book's default reading layout, navigation, search, and mobile controls. Custom styling is limited to application-status colors, a mobile-width fix, and print adjustments.

## Source Files
- Write actual essay drafts in `*.draft.md`
- Keep reusable shared essay answers in `essays/shared-drafts/*.draft.md`
- Use `data/schools.json` as the canonical prompt-title and limit source

The build never changes original drafts or symlinks. It does not export raw prompts, old planning/research notes, the resume, MCAT PDF, AMCAS report, or arbitrary repository files.

## Install
Use Python 3.11+ and Hugo (tested with `0.170.1`; CI pins that version). Hugo Book `v0.16.0` is vendored at its original commit, so no theme download or Git submodule setup is required. No Python packages, Node, or Go installation is needed.

On macOS:

```bash
brew install hugo
```

## Live Preview
```bash
python3 scripts/render_review_site.py --serve
```

Open `http://localhost:1313/`. Edit the original Markdown as usual; the exporter watches drafts, shared sources, and JSON data, and Hugo Book refreshes the browser. Hugo also watches theme/configuration changes. Stop with `Ctrl+C`. Use `--port 1314` if needed.

VS Code provides **Review: Live Preview** and **Review: Build** under Terminal > Run Task. A local HTTP server is required for normal navigation and search; do not open the HTML using `file://`.

## Render Review Pages
From the repo root:

```bash
python3 scripts/render_review_site.py
```

That command exports only the active schools and primary essay drafts into `.review-build/content/`, builds Hugo into `.review-build/public/`, and updates the local `review/` copy. The staging directory is also the only directory uploaded by GitHub Actions. The published output is plain static HTML/CSS/JS.

The theme's optional diagram, mathematical-typesetting, and terminal-player assets are not published. Hugo Book's native search is retained. Source and generated files remain separate, and an unsuccessful Hugo build does not replace the local review output.

## Render Only One Draft Or One Folder
```bash
python3 scripts/render_review_site.py essays/primary/amcas-personal-statement.draft.md
python3 scripts/render_review_site.py schools/uc-riverside
python3 scripts/render_review_site.py --school wisconsin
```

Targeted export refreshes the chosen drafts and all other linked drafts that resolve to the same shared source. It reuses cached metadata for unrelated essays, refreshes school/overview summaries, and leaves unchanged generated Markdown and published files untouched. Hugo still performs a normal fast static build; it does not promise that templates for only one page are evaluated. During live preview Hugo handles incremental rendering.

## What Reviewers Will See
- A compact overview table with per-school completion checkmarks, followed by school pages with essays first
- A native Hugo Book sidebar with collapsible schools, search, and mobile navigation
- Basic title, limit, word-count, and character-count metadata on essay pages
- A shared-source disclosure linking the actual schools using a linked draft
- Interview and rejection labels, with secondary completion tracked separately
- Curated papers and major contributions on separate per-school research pages
- Statistics and estimate provenance inside disclosures instead of large metadata panels

Existing URLs such as `/schools/wisconsin/essays/prompt-01.draft.html` are preserved. `/essays.html` remains an alias of the homepage.

## Track Application Outcomes
Record outcomes in `data/school_application_status.json`. Supported statuses are `interviewed`, `interview_hold`, and `rejected`. Use `interviewed_on`, `hold_on`, or `rejected_on` for a known event date; use `reported_on` when only the date the outcome was reported is known. Reporting dates are not displayed as event dates. An interview hold is displayed separately from an interview invitation, waitlist, or rejection; its unvalidated pre-interview planning figure is retained rather than replaced with a post-interview rate.

Secondary essay completion stays in `data/school_completion_status.json` and is independent of admissions outcomes.

After changing a status, rebuild that school's pages and the homepage:

```bash
python3 scripts/render_review_site.py --school wisconsin
```

The site opens directly to essay review. The former recommendation landing page remains retired, and source PDFs stay in the repository without being exported.

## Publishing
`.github/workflows/deploy-hugo-site.yml` is the sole Pages deployment workflow. On relevant pushes to `main`, it installs the pinned Hugo version, runs the tests, builds `.review-build/public/`, verifies that the root `index.html` is Hugo Book, and deploys that exact directory. The existing `recs.jinsko.com` domain is preserved through `site/static/CNAME`.

Neither the working `review/` directory nor arbitrary repository files are deployment inputs. Old recommendation pages, stale local HTML copies, diagnostics, private PDFs, and application archives are not uploaded. Local preview changes do not become live until committed and pushed.

## Theme and Build Files
- `site/hugo.toml`: configuration, publication allowlist for theme assets, and feature settings
- `site/themes/hugo-book/`: unmodified upstream theme; do not edit it
- `site/THEME.md`: pinned release and the small set of supported overrides
- `site/static/favicon.png`: tracked canonical favicon, originally supplied in `review/`
- `scripts/build_review_content.py`: standard-library-only export, shared-source expansion, and preview watcher
- `scripts/render_review_site.py`: compatibility entry point for existing render commands
- `.review-build/` and `review/`: ignored generated content, caches, and HTML

Run verification with `python3 -m unittest discover -s tests -v`. Hugo integration tests run when Hugo is installed.

The exporter attempts to read iCloud-flagged drafts instead of treating the flag itself as missing content. Hydration attempts have a three-second bound and unique source files are read concurrently. Only genuinely unreadable drafts get an explicit unavailable notice; download those originals in Finder and rebuild. Source files are not modified by rendering.

## Imported Essay Collections
`scripts/import_essay_collection.py` uses a reviewed mapping rather than guessing school matches automatically. The December 1 import maps sections from the applicant's external `MedPersonalStatement.md` using `data/essay-imports/2026-12-01-mapping.json`.

The importer preserves supplied wording, removes explicitly identified leading question paragraphs, and fills placeholders. Only individually reviewed mismatched shared answers may be replaced; those school links become independent drafts without editing the shared source. Personal attestations, gap explanations, and absent answers are not invented. Existing independent completed drafts are protected.

When an essay does not fit the cached question, the reviewed mapping may supply an inferred prompt. Such prompts are labeled on the site, marked `prompt_inferred` in the school data, and retain their original wording under `previous_prompt`. They are not verified portal questions, and the old prompt's limit is not assumed to apply. Other cached limits remain advisory; the import report flags length issues rather than trimming the applicant's prose.

Preview the reviewed import without changing drafts:

```bash
python3 scripts/import_essay_collection.py data/essay-imports/2026-12-01-mapping.json
```

Add `--apply` only after reviewing a new mapping. The audit report in `data/essay-imports/2026-12-01-report.json` preserves prior draft text, symlink destinations, source hashes and section locations, inferred prompts, unmatched placeholders, and length warnings. The report and raw source collection are not exported to the website. GitHub Actions does not rerun imports or need access to the external source file.

## Privacy
Every HTML page, including the homepage, school dashboards, essays, research pages, 404 page, and legacy redirects, carries `noindex, nofollow, nosnippet, noimageindex` directives for general robots, Googlebot, and Bingbot. A shared partial prevents redirect pages from losing the policy. Sitemap and RSS generation remain disabled.

`robots.txt` deliberately allows HTML crawling so search engines can read and honor `noindex`; a blanket `Disallow: /` would prevent this and can leave URL-only results in search. Raw JSON search data, XML and PDF URLs are disallowed instead. This does not disable Hugo Book's browser-side search. See [Google's noindex documentation](https://developers.google.com/search/docs/crawling-indexing/block-indexing) and [Bing's removal guidance](https://www.bing.com/webmasters/help/block-urls-from-bing-264e560a).

GitHub Actions runs `python3 scripts/check_indexing_policy.py .review-build/public` before every deployment and refuses to publish if any HTML page lacks the directives, crawl rules hide those directives, or sitemap/RSS XML reappears.

These are search-engine instructions, **not access control or a guarantee against noncompliant crawlers**. The site and its search index remain publicly accessible by URL. Authentication/password protection is required for actual privacy; a private source repository alone does not make a Pages website private. Existing search listings, if any, disappear only after recrawling or a removal request through the relevant webmaster console. No Google Search Console or Bing Webmaster Tools account was accessed or removal request submitted here.

## Best Practice
- Share a deployed essay URL or print the essay to PDF from your browser; a lone HTML file does not include the shared theme assets
- Keep revising the markdown draft, then rerun the render script whenever you want a fresh review copy
