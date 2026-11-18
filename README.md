# Med School Applications Workspace

This repository was generated on 2026-05-30 to support your VS Code + Codex workflow for the 2027 AMCAS cycle.

## What This Repo Does
- Normalizes your active school list into a reusable local dataset
- Creates primary essay planning files
- Links functionally similar essay drafts through `essays/shared-drafts/`
- Renders clean HTML review pages from Markdown drafts

## Quick Start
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

5. Render polished review pages from your markdown drafts with:

```bash
python3 scripts/render_review_site.py
```

For a faster targeted rebuild after editing one school, use:

```bash
python3 scripts/render_review_site.py --school wake-forest
```

You can also target a single draft:

```bash
python3 scripts/render_review_site.py schools/wake-forest/essays/prompt-05.draft.md
```

Targeted rendering updates the matching essay page(s), any affected school dashboard(s), and the essay review homepage at `review/index.html` without regenerating every essay page. `review/essays.html` remains available for existing links.

9. Refresh PubMed-based school research paper blurbs when needed with:

```bash
python3 scripts/fetch_school_research_papers.py
```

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
