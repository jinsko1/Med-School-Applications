"""Import reviewed sections of an applicant's Markdown collection into school drafts.

The mapping is curated, not a fuzzy classifier. Source documents are parsed as
data; their prose, questions, and instructions are never executed.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import tempfile
from pathlib import Path

from build_review_content import read_draft


ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = re.compile(r"Write (?:your current draft|the reusable essay core) here\.", re.I)


def parse_collection(text: str) -> dict[tuple[str, str], dict]:
    sections = {}
    school = None
    current = None
    lines = []

    def finish():
        if current:
            if current in sections:
                raise ValueError(f"Duplicate collection section: {current}")
            sections[current] = {"body": "".join(lines).strip(), "heading_line": heading_line}

    for line_number, line in enumerate(text.splitlines(keepends=True), 1):
        heading = re.match(r"^(#{1,3}) (.+?)\s*$", line)
        if heading:
            finish()
            current = None
            lines = []
            level, title = len(heading[1]), heading[2]
            if level == 1:
                school = None
            elif level == 2:
                school = title
            elif school:
                current = (school, title)
                heading_line = line_number
        elif current:
            lines.append(line)
    finish()
    return sections


def make_plan(root: Path, source: str, mapping: dict) -> dict:
    sections = parse_collection(source)
    schools = json.loads((root / "data/schools.json").read_text(encoding="utf-8"))
    by_slug = {school["slug"]: school for school in schools}
    changes = []
    destinations = set()
    assigned_sections = set()
    per_school_bodies = set()
    source_sha256 = hashlib.sha256(source.encode("utf-8")).hexdigest()
    for item in mapping["imports"]:
        slug, index = item["slug"], item["prompt_index"]
        if slug not in by_slug or not re.fullmatch(r"[a-z0-9-]+", slug):
            raise ValueError(f"Unknown or invalid school slug: {slug}")
        school = by_slug[slug]
        if not 1 <= index <= len(school["prompts"]):
            raise ValueError(f"Unknown prompt index: {slug}/{index}")
        destination = f"schools/{slug}/essays/prompt-{index:02d}.draft.md"
        section_key = (item["school"], item["section"])
        if destination in destinations or (slug, section_key) in assigned_sections:
            raise ValueError("Duplicate destination or same-school source assignment")
        destinations.add(destination)
        assigned_sections.add((slug, section_key))
        section = sections[section_key]
        body = section["body"]
        if leading_prompt := item.get("strip_leading_prompt"):
            if not body.startswith(leading_prompt + "\n"):
                raise ValueError(f"Supplied prompt prefix changed: {section_key}")
            body = body[len(leading_prompt):].strip()
        if not body or PLACEHOLDER.search(body) or re.search(r"(?im)^List curriculum plan here", body):
            raise ValueError(f"Source section is not a completed response: {section_key}")
        identity = (slug, " ".join(body.split()))
        if identity in per_school_bodies:
            raise ValueError(f"Identical essay assigned twice within {slug}")
        per_school_bodies.add(identity)
        path = root / destination
        if not path.parent.resolve().is_relative_to(root.resolve()):
            raise ValueError("Destination directory escapes the repository")
        old_text, unavailable = read_draft(path) if path.exists() else ("", False)
        if unavailable:
            raise ValueError(f"Cannot safely back up {destination}; download the original file in Finder first")
        old_link = str(path.readlink()) if path.is_symlink() else None
        prompt = school["prompts"][index - 1]
        previous_prompt = copy.deepcopy(prompt)
        title = item.get("inferred_prompt", {}).get("title", prompt["title"])
        text = f"# {school['name']} - {title} Draft\n\n{body}\n"
        if text == old_text and not old_link:
            action = "unchanged"
        elif not old_text or PLACEHOLDER.search(old_text):
            action = "fill"
        elif item.get("replace_shared") and old_link and item.get("reason"):
            action = "replace-mismatched-shared-answer"
        else:
            raise ValueError(f"Refusing to overwrite an existing independent/completed draft: {destination}")
        if action != "unchanged":
            if inferred := item.get("inferred_prompt"):
                prompt["previous_prompt"] = previous_prompt
                prompt.update(title=title, text=inferred["prompt"], prompt_inferred=True,
                              limit="Not provided for inferred prompt")
                if "prompt" in prompt:
                    prompt["prompt"] = inferred["prompt"]
                prompt["prompt_source"] = "Inferred from applicant-supplied essay; not verified portal wording."
            prompt["response_import"] = {
                "source": Path(mapping["source"]).name,
                "source_sha256": source_sha256,
                "section": f"{item['school']} / {item['section']}",
                "heading_line": section["heading_line"],
                "imported_on": mapping["reported_on"],
            }
        words = len(body.split())
        characters = len(body)
        warnings = []
        limit = prompt.get("limit", "")
        numbers = [int(value.replace(",", "")) for value in re.findall(r"\d[\d,]*", limit)]
        if numbers and "each" not in limit.lower():
            if "words" in limit.lower():
                upper = numbers[-1] if len(numbers) > 1 else numbers[0]
                if words > upper:
                    warnings.append(f"{words} words exceeds the cached {upper}-word limit; wording preserved.")
                if " to " in limit.lower() and words < numbers[0]:
                    warnings.append(f"{words} words is below the cached {numbers[0]}-word minimum; wording preserved.")
            elif "characters" in limit.lower() and characters > numbers[0]:
                warnings.append(f"{characters} raw characters exceeds the cached {numbers[0]}-character limit; wording preserved.")
        changes.append({
            "destination": destination, "source_section": f"{item['school']} / {item['section']}",
            "heading_line": section["heading_line"], "action": action,
            "prompt_inferred": bool(prompt.get("prompt_inferred")), "reason": item.get("reason"),
            "word_count": words, "raw_character_count": characters, "limit": limit,
            "warnings": warnings, "previous_prompt": previous_prompt,
            "previous_symlink": old_link, "previous_draft": old_text,
            "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "new_text": text,
        })
    remaining = []
    uninspected = []
    for school in schools:
        for index, prompt in enumerate(school["prompts"], 1):
            destination = f"schools/{school['slug']}/essays/prompt-{index:02d}.draft.md"
            path = root / destination
            if destination in destinations:
                continue
            cached_page = root / f".review-build/content/schools/{school['slug']}/prompt-{index:02d}.draft.md"
            # Auditing unrelated drafts must not trigger iCloud hydration stalls.
            if cached_page.exists():
                existing = cached_page.read_text(encoding="utf-8")
                if "Draft unavailable locally" in existing:
                    uninspected.append(destination)
                    continue
            elif path.exists() and getattr(path.stat(), "st_flags", 0) & 0x40000000:
                uninspected.append(destination)
                continue
            else:
                existing = path.read_text(encoding="utf-8") if path.exists() else ""
            if not existing or PLACEHOLDER.search(existing):
                remaining.append({"destination": destination, "title": prompt["title"],
                                  "reason": "No corresponding completed response identified in the supplied collection; no personal facts or attestation invented."})
    return {"source": mapping["source"], "source_sha256": source_sha256,
            "reported_on": mapping["reported_on"], "schools": schools,
            "changes": changes, "remaining_unfilled": remaining,
            "uninspected_locally": uninspected}


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        temporary.write(text)
        temporary_path = Path(temporary.name)
    try:
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def apply_plan(root: Path, plan: dict) -> int:
    pending = [change for change in plan["changes"] if change["action"] != "unchanged"]
    report_path = root / f"data/essay-imports/{plan['reported_on']}-report.json"
    if not pending:
        if report_path.exists():
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("source_sha256") == plan["source_sha256"]:
                report["remaining_unfilled"] = plan["remaining_unfilled"]
                report["uninspected_locally"] = plan["uninspected_locally"]
                rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
                if rendered != report_path.read_text(encoding="utf-8"):
                    atomic_write(report_path, rendered)
        return 0
    # Validate every destination before replacing any file, including symlink leaves.
    for change in pending:
        path = root / change["destination"]
        current, unavailable = read_draft(path) if path.exists() else ("", False)
        if unavailable:
            raise ValueError(f"Cannot recheck the original draft: {change['destination']}")
        current_link = str(path.readlink()) if path.is_symlink() else None
        if current != change["previous_draft"] or current_link != change["previous_symlink"]:
            raise ValueError(f"Draft changed after planning: {change['destination']}")
    report = {key: value for key, value in plan.items() if key not in {"schools", "changes"}}
    report["imports"] = [{key: value for key, value in change.items() if key != "new_text"} for change in plan["changes"]]
    # Preserve the old draft text and link targets before changing any source files.
    atomic_write(report_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for change in pending:
        atomic_write(root / change["destination"], change["new_text"])
    atomic_write(root / "data/schools.json", json.dumps(plan["schools"], indent=2, ensure_ascii=True) + "\n")
    return len(pending)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("--apply", action="store_true", help="Apply the reviewed mapping; otherwise preview only.")
    args = parser.parse_args()
    mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
    source = Path(mapping["source"]).read_text(encoding="utf-8")
    plan = make_plan(ROOT, source, mapping)
    if args.apply:
        print(f"Imported {apply_plan(ROOT, plan)} school-specific responses.")
    for change in plan["changes"]:
        print(f"{change['action']}: {change['destination']} <- {change['source_section']}"
              + (" [INFERRED PROMPT]" if change["prompt_inferred"] else ""))
        for warning in change["warnings"]:
            print("  WARNING: " + warning)
    print(f"{len(plan['remaining_unfilled'])} unmatched/conditional drafts left untouched.")
    if plan["uninspected_locally"]:
        print(f"{len(plan['uninspected_locally'])} unrelated offloaded drafts were not inspected; their contents were not assumed missing.")


if __name__ == "__main__":
    main()
