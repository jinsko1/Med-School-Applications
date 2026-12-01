# Hugo Book

The theme in `themes/hugo-book/` is an unmodified upstream archive of **v0.16.0**, commit `c3319fd7fa8fa18f8f2c3dcaa4f7193652f88b15`:

https://github.com/alex-shpak/hugo-book/tree/v0.16.0

The upstream MIT license is included. The vendored release makes local and CI builds independent of theme downloads, Go modules, or Git submodules.

Keep theme files unchanged. Site-specific additions use Hugo Book's supported extension points:

- `assets/styles/custom.css`: status colors, a mobile-width fix, and print-only adjustments.
- `layouts/_partials/docs/inject/head.html` and `layouts/_partials/review/robots.html`: shared search-exclusion metadata for every HTML page, also used by the legacy alias.
- `layouts/_partials/docs/html-head-favicon.html`: use the applicant's PNG instead of the theme's favicon.
- `layouts/_shortcodes/review-status.html`: completion and application-status indicators.
- `layouts/alias.html`: keep the legacy `essays.html` redirect on the current host during local previews.

The theme's base layout, navigation, search, typography, mobile controls, and table of contents are unchanged. Optional KaTeX, Mermaid, and terminal-player assets are not mounted into the published site because the essays do not use them. Search retains the theme's MiniSearch asset.

Generated content lives outside this directory in `.review-build/content/`. Edit the original drafts under `essays/` and `schools/`, not generated pages.
