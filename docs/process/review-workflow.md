# Review Workflow

## Goal
Write in markdown, but show mentors and reviewers something much cleaner than raw source files.

## Source Files
- Write actual essay drafts in `*.draft.md`
- Keep reusable shared essay answers in `essays/shared-drafts/*.draft.md`
- Add school-specific strategy directly in the relevant `prompt-XX.draft.md`
- Use `data/schools.json` as the canonical prompt-title and limit source

## Render Review Pages
From the repo root:

```bash
python3 scripts/render_review_site.py
```

That command builds polished HTML review pages in `review/`.

## Render Only One Draft Or One Folder
```bash
python3 scripts/render_review_site.py essays/primary/amcas-personal-statement.draft.md
python3 scripts/render_review_site.py schools/uc-riverside
```

## What Reviewers Will See
- Your draft in a clean reading layout
- Basic title, limit, word-count, and character-count metadata
- Shared-source information when multiple schools use the same linked draft
- A review index page at `review/index.html`
- Interview and rejection labels on school cards, dashboards, and individual school essays

## Track Application Outcomes
Record outcomes in `data/school_application_status.json`. Supported statuses are `interviewed` and `rejected`. Use `interviewed_on` or `rejected_on` for a known event date; use `reported_on` when only the date the outcome was reported is known. Reporting dates are not displayed as event dates.

Secondary essay completion stays in `data/school_completion_status.json` and is independent of admissions outcomes.

After changing a status, rebuild that school's pages and the homepage:

```bash
python3 scripts/render_review_site.py --school wisconsin
```

The site opens directly to essay review. The former recommendation landing page and its published resume and MCAT PDF copies are retired. Source PDFs in the repository are preserved. Existing `essays.html` links still open the essay index.

## Best Practice
- Share the rendered HTML page or print it to PDF from your browser
- Keep revising the markdown draft, then rerun the render script whenever you want a fresh review copy
