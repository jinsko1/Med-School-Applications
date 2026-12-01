"""Export existing application drafts to Hugo Book without modifying their sources."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from admissions_estimates import apply_application_chance, chance_display


ROOT = Path(__file__).resolve().parents[1]
UF_DATALESS = 0x40000000


def load_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_if_changed(path: Path, text: str) -> bool:
    if (path.exists() and not getattr(path.stat(), "st_flags", 0) & UF_DATALESS
            and path.read_text(encoding="utf-8") == text):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)
    return True


def read_draft(path: Path) -> tuple[str, bool]:
    if getattr(path.stat(), "st_flags", 0) & UF_DATALESS:
        # File Provider can retain this flag even when the contents are readable.
        # Bound hydration attempts instead of declaring every flagged essay missing.
        try:
            result = subprocess.run(["/bin/cat", str(path)], capture_output=True,
                                    encoding="utf-8", check=True, timeout=3)
            return result.stdout, False
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            pass
        return (
            "# Draft temporarily unavailable\n\n"
            "This Markdown file is offloaded to iCloud. Download the original file "
            "in Finder, then render again to display its essay.\n",
            True,
        )
    return path.read_text(encoding="utf-8"), False


def plain_text(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return re.sub(r"\s+", " ", re.sub(r"[*_`>~-]", " ", text)).strip()


def cell(text: object) -> str:
    return html.escape(str(text or "Not listed")).replace("|", "&#124;").replace("\n", " ")


def link(title: str, url: str) -> str:
    return f"[{cell(title)}](<{url}>)"


def shortcode(name: str, *args: object) -> str:
    return "{{< " + name + " " + " ".join(json.dumps(str(arg)) for arg in args) + " >}}"


def badge(kind: str, label: str) -> str:
    return shortcode("review-status", kind, label)


def details(title: str, body: str) -> str:
    return '{{% details ' + json.dumps(title) + ' %}}\n\n' + body + '\n\n{{% /details %}}'


def page(title: str, body: str, **params) -> str:
    front_matter = {"title": title, **params}
    return json.dumps(front_matter, indent=2, ensure_ascii=True) + "\n\n" + body.strip() + "\n"


def status_text(record: dict | None) -> str:
    if not record:
        return "Awaiting decision"
    stage = record["status"]
    labels = {
        "interviewed": ("Interviewed", "interviewed_on"),
        "rejected": ("Rejected", "rejected_on"),
        "interview_hold": ("Interview Hold", "hold_on"),
    }
    if stage not in labels:
        raise ValueError(f"Unsupported application status: {stage}")
    label, date_key = labels[stage]
    text = badge(stage.replace("_", "-"), label)
    event_date = record.get(date_key)
    if event_date:
        text += f" ({event_date})"
    return text


def shared_members(root: Path, draft: Path, groups: list[dict]) -> tuple[str | None, list[dict]]:
    if not draft.is_symlink():
        return None, []
    target = draft.resolve()
    for group in groups:
        if (root / group["shared_draft"]).resolve() != target:
            continue
        members = [
            member for member in group["members"]
            if (root / member["draft_path"]).is_symlink()
            and (root / member["draft_path"]).resolve() == target
        ]
        return group["shared_draft"], members
    return target.relative_to(root.resolve()).as_posix(), []


def essay_record(root: Path, draft: Path, school: dict | None, groups: list[dict], texts: dict | None = None) -> tuple[dict, str]:
    if not draft.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Draft symlink escapes the application repository: {draft}")
    text, unavailable = texts[draft.resolve()] if texts is not None else read_draft(draft)
    heading = re.search(r"^# (.+)$", text, flags=re.M)
    title = heading.group(1).removesuffix(" Draft") if heading else draft.stem
    limit = None
    prompt_inferred = False
    weight = 10
    if school:
        match = re.fullmatch(r"prompt-(\d+)\.draft\.md", draft.name)
        if match:
            weight = int(match.group(1))
            prompts = school.get("prompts", [])
            if 0 < weight <= len(prompts):
                title = prompts[weight - 1].get("title") or title
                limit = prompts[weight - 1].get("limit")
                prompt_inferred = prompts[weight - 1].get("prompt_inferred", False)
        slug = school["slug"]
        generated_path = f"schools/{slug}/{draft.name}"
    else:
        slug = None
        generated_path = f"primary/{draft.name}"
        companion = draft.with_name(draft.name.replace(".draft.md", ".md"))
        if companion.exists():
            companion_text, _ = texts[companion.resolve()] if texts is not None else read_draft(companion)
            match = re.search(r"\b\d[\d,]*\s+(?:characters?|words?)\b(?:\s+including\s+spaces)?", companion_text, flags=re.I)
            limit = match.group(0) if match else None
    source = draft.relative_to(root).as_posix()
    shared_source, members = shared_members(root, draft, groups)
    answer = re.sub(r"\A\s*# [^\n]*\n?", "", text, count=1).strip()
    plain = plain_text(answer)
    record = {
        "source": source,
        "school_slug": slug,
        "title": title,
        "limit": limit,
        "prompt_inferred": prompt_inferred,
        "weight": weight,
        "url": "/" + str(Path(source).with_suffix(".html")).replace("\\", "/"),
        "generated_path": generated_path,
        "word_count": len(plain.split()) if not unavailable else None,
        "char_count": len(answer) if not unavailable else None,
        "unavailable": unavailable,
        "shared_source": shared_source,
        "shared_members": members,
    }
    return record, text


def essay_body(record: dict, text: str, school: dict | None, status: dict | None) -> str:
    body = [f"# {record['title']}"]
    if school:
        body += [link(school["name"], f"/schools/{school['slug']}/"), status_text(status)]
    else:
        body.append(link("Primary essays", "/primary/"))
    counts = "Draft unavailable locally" if record["unavailable"] else (
        f"{record['word_count']} words / {record['char_count']} characters"
    )
    if record["limit"]:
        counts += f" / Limit: {record['limit']}"
    body.append(f"<p class=\"review-tools\"><small>{html.escape(counts)}</small></p>")
    if record.get("prompt_inferred"):
        body.append('<p class="review-tools"><small>Prompt inferred from the supplied essay; not verified portal wording.</small></p>')
    body.append(re.sub(r"\A\s*# [^\n]*\n?", "", text, count=1).strip())
    if record["shared_source"]:
        members = "\n".join(
            "- " + link(member["school"], "/" + str(Path(member["draft_path"]).with_suffix(".html")))
            + ": " + member["prompt_title"]
            for member in record["shared_members"]
        )
        body.append(details("Shared essay: schools using this source", (
            f"Edit `{record['shared_source']}` or any linked school draft; they share the same source.\n\n{members}"
        )))
    return "\n\n".join(body)


def essay_list(entries: list[dict]) -> str:
    return "\n".join(
        f"- {link(entry['title'], entry['url'])}"
        + (f" - {entry['limit']}" if entry["limit"] else "")
        + (" (inferred prompt)" if entry.get("prompt_inferred") else "")
        for entry in sorted(entries, key=lambda entry: (entry["weight"], entry["title"]))
    )


def school_body(school: dict, entries: list[dict], status: dict | None, complete: bool, portal: dict | None) -> str:
    slug = school["slug"]
    body = [f"# {school['name']}", status_text(status)]
    if complete:
        body.append(badge("complete", "Secondary essays complete"))
    if portal:
        body.append('{{< button href=' + json.dumps(portal["url"]) + ' >}}Secondary portal{{< /button >}}')
    body += ["## Essays", essay_list(entries), "## School information"]
    body.append(link("Research and major contributions", f"/schools/{slug}/research/"))
    facts = (
        "| | |\n| --- | --- |\n"
        f"| Location | {cell(school.get('location'))} |\n"
        f"| GPA median | {cell(school.get('median_gpa'))} |\n"
        f"| MCAT median | {cell(school.get('median_mcat'))} |\n"
        f"| Annual cost of attendance | {cell(school.get('coa_per_year'))} |\n\n"
        + school.get("why_school_fact", "") + "\n\n"
        + link("Official admissions website", school["official_url"])
    )
    body.append(details("Statistics and school context", facts))
    basis = school.get("estimated_admit_chance_basis", "No estimate is available.")
    for source in school.get("estimated_admit_chance_sources", []):
        basis += "\n\n" + link(source["label"], source["url"])
    body.append(details(f"Admissions figure: {chance_display(school)} - basis and limitations", basis))
    return "\n\n".join(body)


def research_body(school: dict, papers: list[dict], contribution: dict | None) -> str:
    body = [f"# Research at {school['name']}", link("Back to school and essays", f"/schools/{school['slug']}/")]
    if contribution:
        body += [
            "## Major contribution",
            "### " + link(contribution["title"], contribution["source_url"]),
            contribution["contribution"],
        ]
        if contribution.get("writer_note"):
            body.append(contribution["writer_note"])
    if papers:
        body.append("## Selected papers")
        for paper in papers:
            body += ["### " + link(paper["title"], paper["url"]),
                     " / ".join(str(paper[key]) for key in ("journal", "year") if paper.get(key)),
                     paper["synopsis"]]
    if not contribution and not papers:
        body.append("No research contribution or paper has been selected for this school.")
    body.append("These existing research notes are writing leads. Verify the original paper and the institution's role before citing a contribution.")
    return "\n\n".join(body)


def export_site(root: Path, targets: list[Path] | None = None) -> dict:
    build = root / ".review-build"
    content = build / "content"
    cache = load_json(build / "content-manifest.json", {"entries": {}, "pages": []})
    schools = load_json(root / "data/schools.json", [])
    statuses = load_json(root / "data/school_application_status.json", {})
    references = load_json(root / "data/admissions_reference_rates.json", {})
    completion = load_json(root / "data/school_completion_status.json", {})
    portals = load_json(root / "data/secondary_portals.json", {})
    papers = load_json(root / "data/school_research_papers.json", {})
    contributions = load_json(root / "data/school_major_contributions.json", {})
    groups = load_json(root / "data/shared_essay_groups.json", [])
    if not schools:
        raise ValueError("No active schools found in data/schools.json")
    if len({school["slug"] for school in schools}) != len(schools):
        raise ValueError("School slugs must be unique")
    for school in schools:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", school["slug"]):
            raise ValueError(f"Invalid school slug: {school['slug']}")
    schools = sorted([
        apply_application_chance(school, statuses.get(school["slug"]), references.get(school["slug"]))
        for school in schools
    ], key=lambda school: school["name"].lower())
    drafts = [(draft, None) for draft in sorted((root / "essays/primary").glob("*.draft.md"))]
    for school in schools:
        drafts.extend((draft, school) for draft in sorted((root / "schools" / school["slug"] / "essays").glob("*.draft.md")))
    chosen = None
    if targets:
        matched = [draft for draft, _ in drafts if any(draft == target or target in draft.parents for target in targets)]
        if not matched:
            raise ValueError("No active essay drafts match the requested targets")
        # A linked draft edit also refreshes every school using that same source.
        chosen = {draft.resolve() for draft in matched}
    to_read = set()
    for draft, school in drafts:
        cached = cache["entries"].get(draft.relative_to(root).as_posix())
        if chosen is None or draft.resolve() in chosen or not cached or not (content / cached["generated_path"]).exists():
            resolved = draft.resolve()
            if not resolved.is_relative_to(root.resolve()):
                raise ValueError(f"Draft symlink escapes the application repository: {draft}")
            to_read.add(resolved)
            if not school:
                companion = draft.with_name(draft.name.replace(".draft.md", ".md"))
                if companion.exists():
                    to_read.add(companion.resolve())
    with ThreadPoolExecutor(max_workers=8) as pool:
        texts = dict(zip(to_read, pool.map(read_draft, to_read)))
    pages = {}
    entries = {}
    by_school = defaultdict(list)
    updated_drafts = 0
    for draft, school in drafts:
        source = draft.relative_to(root).as_posix()
        record = cache["entries"].get(source)
        if chosen is None or draft.resolve() in chosen or not record or not (content / record["generated_path"]).exists():
            record, text = essay_record(root, draft, school, groups, texts)
            body = essay_body(record, text, school, statuses.get(school["slug"]) if school else None)
            pages[record["generated_path"]] = page(record["title"], body, url=record["url"], weight=record["weight"], bookToC=False)
            updated_drafts += 1
        entries[source] = record
        by_school[record["school_slug"]].append(record)
    total = len(schools)
    home = ["# Essay review",
            "Read your " + link("primary essays", "/primary/") + " or choose a school below.",
            "| School | Secondary | Application | Figure |\n| --- | --- | --- | --- |"]
    for school in schools:
        slug = school["slug"]
        complete = completion.get(slug, {}).get("secondary_essays") == "complete"
        home.append("| " + " | ".join([
            link(school["name"], f"/schools/{slug}/"),
            badge("complete", "Done") if complete else "In progress",
            status_text(statuses.get(slug)),
            chance_display(school),
        ]) + " |")
        pages[f"schools/{slug}/_index.md"] = page(
            school["name"], school_body(school, by_school[slug], statuses.get(slug), complete, portals.get(slug)),
            bookCollapseSection=True,
        )
        pages[f"schools/{slug}/research.md"] = page(
            "Research", research_body(school, papers.get(slug, []), contributions.get(slug)), weight=1000,
        )
    home += [details("About the figures", (
        "Percentages are unvalidated planning estimates, not personal probabilities. "
        "For interviewed schools, a sourced historical post-interview cohort rate is shown when available; "
        "rejected applications show 0%. Open a school's admissions-figure disclosure for the basis and sources."
    ))]
    pages["_index.md"] = page("Essay review", "\n\n".join(home[:3]) + "\n" + "\n".join(home[3:-1]) + "\n\n" + home[-1], aliases=["/essays.html"], bookToC=False)
    pages["primary/_index.md"] = page("Primary essays", "# Primary essays\n\n" + essay_list(by_school[None]), weight=1)
    pages["schools/_index.md"] = page("Schools", "# Schools\n\n" + "\n".join(
        "- " + link(school["name"], f"/schools/{school['slug']}/") for school in schools
    ), weight=2)
    written = sum(write_if_changed(content / path, text) for path, text in pages.items())
    owned = set(pages) | {record["generated_path"] for record in entries.values()}
    for stale in set(cache["pages"]) - owned:
        stale_path = content / stale
        if stale_path.resolve().is_relative_to(content.resolve()) and stale_path.is_file():
            stale_path.unlink()
    manifest = {"entries": entries, "pages": sorted(owned)}
    write_if_changed(build / "content-manifest.json", json.dumps(manifest, indent=2) + "\n")
    return {"schools": total, "essays": len(entries), "updated_drafts": updated_drafts, "written_pages": written,
            "unavailable": [record["source"] for record in entries.values() if record["unavailable"]]}


def publish_output(root: Path, staging: Path) -> None:
    destination = root / "review"
    manifest_path = root / ".review-build/output-manifest.json"
    previous_hashes = load_json(manifest_path, {})
    previous = set(previous_hashes)
    if not manifest_path.exists():
        # Retire only known HTML output from the former renderer, not user assets.
        for folder in ("schools", "essays"):
            previous.update(path.relative_to(destination).as_posix() for path in (destination / folder).rglob("*.html"))
    current = {}
    for source in staging.rglob("*"):
        if not source.is_file():
            continue
        relative = source.relative_to(staging)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        target = destination / relative
        previous_record = previous_hashes.get(relative.as_posix())
        unchanged = (target.exists() and isinstance(previous_record, dict)
                     and previous_record.get("sha256") == digest
                     and previous_record.get("mtime_ns") == target.stat().st_mtime_ns)
        if not unchanged:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name("." + target.name + ".tmp")
            shutil.copyfile(source, temporary)
            temporary.replace(target)
        current[relative.as_posix()] = {"sha256": digest, "mtime_ns": target.stat().st_mtime_ns}
    for stale in previous - set(current):
        target = destination / stale
        if target.resolve().is_relative_to(destination.resolve()) and target.is_file():
            target.unlink()
    write_if_changed(manifest_path, json.dumps(current, indent=2, sort_keys=True) + "\n")


def source_snapshot(root: Path) -> dict[str, tuple[int, int, str]]:
    paths = list((root / "data").glob("*.json"))
    paths += list((root / "essays/primary").glob("*.md"))
    paths += list((root / "essays/shared-drafts").glob("*.draft.md"))
    paths += list((root / "schools").glob("*/essays/*.draft.md"))
    return {str(path): (path.stat().st_mtime_ns, path.stat().st_size, str(path.resolve())) for path in paths if path.exists()}


def serve(root: Path, hugo: str, port: int) -> None:
    command = [hugo, "server", "--source", str(root / "site"), "--destination", str(root / "review"),
               "--cacheDir", str(root / ".review-build/hugo-cache"),
               "--bind", "127.0.0.1", "--port", str(port)]
    previous = source_snapshot(root)
    process = subprocess.Popen(command)
    try:
        while process.poll() is None:
            time.sleep(1)
            snapshot = source_snapshot(root)
            if snapshot != previous:
                try:
                    export_site(root)
                    previous = snapshot
                except (OSError, ValueError) as error:
                    print(f"Draft update not ready: {error}", flush=True)
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*", help="Optional original draft files or school folders.")
    parser.add_argument("--school", action="append", default=[], help="Refresh one school; may be repeated.")
    parser.add_argument("--serve", action="store_true", help="Preview with live reload while editing original Markdown.")
    parser.add_argument("--port", type=int, default=1313)
    parser.add_argument("--export-only", action="store_true", help="Export Hugo content without building HTML.")
    args = parser.parse_args()
    hugo = shutil.which("hugo")
    if not hugo and not args.export_only:
        parser.error("Hugo is required. On macOS install it with: brew install hugo")
    known = {school["slug"] for school in load_json(ROOT / "data/schools.json", [])}
    if set(args.school) - known:
        parser.error("Unknown school slug(s): " + ", ".join(sorted(set(args.school) - known)))
    targets = [ROOT / path for path in args.targets] + [ROOT / "schools" / slug for slug in args.school]
    try:
        result = export_site(ROOT, None if args.serve else targets or None)
        if result["unavailable"]:
            print(f"Warning: {len(result['unavailable'])} iCloud-offloaded drafts show an unavailable notice; source files are unchanged.", flush=True)
        print(f"Prepared {result['schools']} schools and {result['essays']} essays; "
              f"updated {result['written_pages']} generated Markdown pages.", flush=True)
        if args.export_only:
            return
        staging = ROOT / ".review-build/public"
        if staging.exists():
            shutil.rmtree(staging)
        subprocess.run([hugo, "--source", str(ROOT / "site"), "--destination", str(staging),
                        "--cacheDir", str(ROOT / ".review-build/hugo-cache"),
                        "--cleanDestinationDir", "--minify", "--printPathWarnings"], check=True)
        publish_output(ROOT, staging)
        print(f"Hugo Book review site: {ROOT / 'review/index.html'}", flush=True)
        if args.serve:
            serve(ROOT, hugo, args.port)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Review build failed: {error}\n")


if __name__ == "__main__":
    main()
