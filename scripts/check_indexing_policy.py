"""Fail deployment if any generated HTML page loses the site's no-index policy."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path


DIRECTIVES = {"noindex", "nofollow", "nosnippet", "noimageindex"}
AGENTS = ("robots", "googlebot", "bingbot")


class RobotsTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_head = False
        self.directives = {}

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.in_head = True
        if tag == "meta" and self.in_head:
            attrs = dict(attrs)
            name = (attrs.get("name") or "").lower()
            if name in AGENTS:
                self.directives.setdefault(name, set()).update(
                    item.strip().lower() for item in (attrs.get("content") or "").split(",")
                )

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


def validate_html(text: str, label: str) -> None:
    parser = RobotsTags()
    parser.feed(text)
    for agent in AGENTS:
        actual = parser.directives.get(agent, set())
        missing = DIRECTIVES - actual
        if missing:
            raise ValueError(f"{label}: {agent} is missing {', '.join(sorted(missing))}")
        if {"index", "follow"} & actual:
            raise ValueError(f"{label}: conflicting index/follow directive for {agent}")


def validate_site(root: Path) -> int:
    if not (root / "index.html").is_file():
        raise ValueError(f"No homepage found in {root}")
    pages = list(root.rglob("*.html"))
    for page in pages:
        validate_html(page.read_text(encoding="utf-8"), page.relative_to(root).as_posix())
    rules = {
        (name.strip().lower(), value.strip())
        for line in (root / "robots.txt").read_text(encoding="utf-8").splitlines()
        if ":" in (clean := line.split("#", 1)[0])
        for name, value in [clean.split(":", 1)]
    }
    if ("user-agent", "*") not in rules or ("disallow", "/") in rules:
        raise ValueError("robots.txt must let crawlers read the HTML noindex directives")
    if not {("disallow", "/*.json"), ("disallow", "/*.xml"), ("disallow", "/*.pdf")} <= rules:
        raise ValueError("robots.txt must block raw JSON, XML and PDF resources")
    if list(root.rglob("*.xml")):
        raise ValueError("Sitemap/RSS XML must not be published")
    return len(pages)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, nargs="?", default=Path(".review-build/public"))
    args = parser.parse_args()
    try:
        count = validate_site(args.site)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Indexing policy check failed: {error}\n")
    print(f"Verified no-index policy on all {count} HTML pages, robots.txt, and disabled sitemap/RSS output.")


if __name__ == "__main__":
    main()
