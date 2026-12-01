"""Keep displayed admissions figures consistent with known application outcomes."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def load_chance_inputs(root: Path) -> tuple[dict, dict]:
    def read_mapping(name: str) -> dict:
        path = root / "data" / name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    return read_mapping("school_application_status.json"), read_mapping("admissions_reference_rates.json")


def apply_application_chance(school: dict, status: dict | None, reference: dict | None) -> dict:
    """Condition on stage without claiming a cohort rate predicts one applicant."""
    result = dict(school)
    stage = (status or {}).get("status")
    if result.get("estimated_admit_chance_kind", "pre_interview_heuristic") == "pre_interview_heuristic":
        baseline = {
            key: result[key]
            for key in (
                "estimated_admit_chance_percent",
                "estimated_admit_chance_label",
                "estimated_admit_chance_basis",
                "estimated_admit_chance_assumptions",
            )
            if key in result
        }
    else:
        baseline = result.get("pre_interview_admit_chance", {})
    result.update(baseline)
    result["pre_interview_admit_chance"] = baseline
    # Always clear derived fields so a previous stage cannot leak into a new one.
    result["estimated_admit_chance_sources"] = []
    result["estimated_admit_chance_kind"] = "pre_interview_heuristic"
    if stage == "rejected":
        result.update(
            estimated_admit_chance_percent=0,
            estimated_admit_chance_label="known rejection",
            estimated_admit_chance_kind="known_outcome",
            estimated_admit_chance_basis=(
                "0% for this application cycle because you reported a rejection. "
                "This is a known outcome, not an estimate of your competitiveness in future cycles."
            ),
        )
    elif stage == "interview_hold":
        result.update(
            estimated_admit_chance_label="pre-interview hold; unvalidated planning heuristic",
            estimated_admit_chance_kind="interview_hold_heuristic",
            estimated_admit_chance_basis=(
                "You reported an interview hold, not an interview invitation, admissions waitlist, or rejection. "
                "No validated hold-specific probability is available here. The displayed figure remains the "
                "original unvalidated pre-interview planning estimate, not a post-interview offer rate. "
                + result.get("estimated_admit_chance_basis", "")
            ),
        )
    elif stage == "interviewed":
        result.update(
            estimated_admit_chance_percent=None,
            estimated_admit_chance_label="post-interview probability unknown",
            estimated_admit_chance_kind="post_interview_unknown",
            estimated_admit_chance_basis=(
                "You have interviewed; the pre-interview estimate no longer applies. "
                "No verified historical offer/interview counts are available here. "
                "Matriculants divided by interviewees is not an offer rate."
            ),
        )
        if reference:
            offers = reference["offers"]
            interviews = reference["interviews"]
            if not 0 <= offers <= interviews or interviews <= 0:
                raise ValueError(f"Invalid offer/interview counts for {school['slug']}")
            result.update(
                estimated_admit_chance_percent=round(100 * offers / interviews),
                estimated_admit_chance_label="historical post-interview benchmark",
                estimated_admit_chance_kind="post_interview_reference",
                estimated_admit_chance_basis=(
                    f"Historical {reference['year']} {reference['population']} post-interview offer rate: "
                    f"{offers} offers / {interviews} interviews = {100 * offers / interviews:.1f}%. "
                    f"{reference['limitations']} Your GPA, MCAT, activities and interview performance "
                    "cannot be translated into a validated personal probability using these aggregate counts. "
                    "No additional GPA, MCAT, mission-fit or residency multiplier is applied after interview. "
                    f"Sources checked {reference['checked_on']}."
                ),
                estimated_admit_chance_sources=reference["sources"],
            )
    return result


def chance_display(school: dict) -> str:
    percent = school.get("estimated_admit_chance_percent")
    if percent is None:
        return "Unknown"
    prefix = "" if school.get("estimated_admit_chance_kind") == "known_outcome" else "~"
    return f"{prefix}{percent}%"
