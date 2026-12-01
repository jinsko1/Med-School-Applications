# Med School Applications Workspace

Markdown essays and application records for the 2027 AMCAS cycle, presented through Hugo Book.

## What This Repo Does
- Normalizes your active school list into a reusable local dataset
- Keeps primary and secondary essay drafts in their original Markdown files
- Links functionally similar essay drafts through `essays/shared-drafts/`
- Renders the application notebook with the minimally customized Hugo Book theme

## Quick Start
Install [Hugo](https://gohugo.io/installation/) (tested with `0.170.1`). On macOS:

```bash
brew install hugo
```

Python 3.11+ and Hugo are the only build requirements. There is no Python package installation, Node toolchain, or runtime server dependency for the published site.

1. Draft primary materials in `essays/primary/`.
2. Write actual essay drafts in `*.draft.md`. Some are linked to shared source drafts in `essays/shared-drafts/`.
3. Refresh shared essay links after school-list or prompt changes with:

```bash
python3 scripts/sync_shared_essay_drafts.py
```

4. Refresh school metadata from the current school list and work/activities themes with:

```bash
python3 scripts/enrich_school_metadata.py
```

5. Build the Hugo Book review site from your existing Markdown drafts:

```bash
python3 scripts/render_review_site.py
```

For live browser preview while editing the original drafts:

```bash
python3 scripts/render_review_site.py --serve
```

Open `http://localhost:1313/`. Stop with `Ctrl+C`. In VS Code, the equivalent tasks are **Review: Build** and **Review: Live Preview**. Use the local server rather than opening HTML through `file://`.

For a faster targeted rebuild after editing one school, use:

```bash
python3 scripts/render_review_site.py --school wake-forest
```

You can also target a single draft:

```bash
python3 scripts/render_review_site.py schools/wake-forest/essays/prompt-05.draft.md
```

Targeted rendering refreshes the selected drafts and every linked shared-source recipient. Unchanged generated Markdown and published files are not rewritten. Hugo then assembles the site quickly using its shared theme assets. The original essay URLs and `essays.html` entry point remain available.

6. Refresh PubMed-based school research paper blurbs when needed:

```bash
python3 scripts/fetch_school_research_papers.py
```

The theme/configuration live in `site/`; generated Hugo content and caches live in `.review-build/`; local HTML lives in `review/`. Never edit the generated copies. See `docs/process/review-workflow.md` and `site/THEME.md`.

## Published Website
The website at **https://recs.jinsko.com/** opens directly to Hugo Book's essay overview. `.github/workflows/deploy-hugo-site.yml` builds and deploys only `.review-build/public/` after relevant changes are pushed to `main`. It does not publish old HTML exports or source PDFs.

The former recommendation landing page, one-time workspace generator, unused renderer packages/environment, and decorative images are retired. Application documents, interview preparation, school-list utilities, MSAR data, and archived application work are retained as source/reference material, not published website content.

## Important Notes
- Prompt sets in this repo use the latest public sources I could verify on 2026-05-30. Some schools are using 2024 Admit.org archives; a smaller number use newer 2025-2026 prompts from alternate public advising sources where Admit.org did not expose the full prompt text.
- Treat prompt metadata as a drafting aid, not as a substitute for checking each school’s live portal when secondaries open.
- The active MD school list currently includes 32 schools.
- Shared draft sync details live in `docs/process/shared-essay-sync.md`.
- School-list percentages are unvalidated planning heuristics. After an interview, a sourced historical cohort benchmark replaces the pre-interview figure; rejection shows 0%. Personal post-interview probabilities cannot be calculated from these aggregate data. Details and sources live in `docs/process/school-list-estimates.md`.
- School research paper blurbs are curated PubMed-affiliated results stored in `data/school_research_papers.json`; weak matches are intentionally left blank, and any paper should still be verified before naming it in a final essay.
- Major contribution cards live in `data/school_major_contributions.json`; read the writer note because some are alumni, parent-university, namesake, or health-system contributions rather than discoveries made directly inside the current MD program.
- Live secondary portal links live in `data/secondary_portals.json`; add new schools there as portals arrive.
- Completed secondary essay checkmarks live in `data/school_completion_status.json`; add a school slug there when every secondary essay for that school is done.
- Interview and admissions outcomes live in `data/school_application_status.json`, separately from secondary completion. Rebuild the affected school after updating a status.
