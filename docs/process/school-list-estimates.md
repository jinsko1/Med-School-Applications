# School-List Estimates

The percentages shown in the review index are heuristic planning estimates, not true admissions probabilities.

## Application-Stage Updates
Known outcomes and interviews take precedence over pre-interview estimates. These rules apply both when enriching metadata and when rendering, so a deployment or a status-only edit cannot silently restore a stale estimate.

- A reported rejection displays `0%` for this cycle, not an estimate about future applications.
- An interview hold is labeled separately with its reported event date. It is not treated as an interview, admissions waitlist, or rejection, and does not receive a made-up probability adjustment; the existing unvalidated pre-interview heuristic remains visible with an explanation.
- After an interview, a sourced historical offer/interview rate is shown as a **cohort benchmark**, not a personalized probability. Without offer counts the figure is `Unknown`; enrolled/interviewed is not an acceptance rate.
- Unchanged schools retain their old pre-interview heuristics. One school's decision is not used to invent a multiplier for other schools. No timing penalty is inferred solely from today's date or a lack of reported interviews.
- Baseline figures are preserved in `pre_interview_admit_chance` for provenance and for correcting a mistakenly recorded status.

### Wisconsin: Updated November 18, 2026
Wisconsin's old `~1%` figure was an unvalidated **pre-interview** heuristic. Now that you interviewed, the card shows `~50%`, computed as **298 offers / 593 interviews = 50.3%** in [Admit.org's 2025 overall application statistics](https://med.admit.org/school-rankings/university-of-wisconsin-school-of-medicine-and-public-health). This is a secondary-source historical benchmark for all residency groups, not your personal chance or a verified out-of-state acceptance rate. The offer count is not independently confirmed by UW or live MSAR.

For comparison, [UW's current 2026 entering-class profile](https://www.med.wisc.edu/education/md-program/admissions/entering-class-profile/) lists 586 interviews and a class of 171 students, including 58 out-of-state students. It does not establish the total number of offers; those counts are not mixed with the different-year 2025 counts.

The local cached 2027 MSAR profile (`data/msar/2027/profiles/188.json`) lists 270 nonresident interviews and 43 nonresident matriculants, but no nonresident offer count. **43 / 270 = 15.9% is a matriculation/interview ratio, not an acceptance probability.** No live signed-in MSAR session was accessed for this update. There is no validated basis here to turn your 3.73 GPA, 520 MCAT, activities, mission fit or unknown interview assessment into a precise personal post-interview probability.

References, cohort/year, limitations and the verification date are stored in `data/admissions_reference_rates.json`. Application stages live in `data/school_application_status.json`.

To update only the affected metadata and pages:

```bash
python3 scripts/enrich_school_metadata.py --school wisconsin --school virginia-tech-carilion
python3 scripts/render_review_site.py --school wisconsin --school virginia-tech-carilion
```

## Where The Numbers Come From
- Cached 2027 MSAR-style school profiles in `data/msar/2027/profiles/*.json`.
- Cached applicant/interview/matriculant counts by residency category from each school's `medSchoolMatDatas` section.
- Cached school GPA and MCAT medians from `data/schools.json` and the MSAR profile summary; these summaries do not establish the distribution of all applicants who received offers.
- Applicant assumptions in `scripts/enrich_school_metadata.py`: California resident, GPA `3.73`, MCAT `520`, strong research/service/clinical/leadership profile.
- Mission-fit adjustments inferred from prompt themes, MSAR-style selection language, and your work/activities.

## Estimate Recipe
1. Pick the relevant residency bucket: California resident for California schools, out-of-state for public non-California schools, and total pool for private schools.
2. Compute a rough base from cached school selectivity: applicant-to-interview and applicant-to-matriculant counts.
3. Adjust for MCAT and GPA distance from the school's accepted-student medians.
4. Adjust for in-state or out-of-state context.
5. Add a small mission-fit adjustment for research, service, clinical, health-equity, public-health, leadership, and community alignment.

## How To Use
Use the percentage as a sorting signal. A `12%` school is not a promise; it means the school is comparatively more favorable than a `3%` school under the assumptions above.

If your final GPA or MCAT differs from these assumptions, rerun or edit `scripts/enrich_school_metadata.py`.
