import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from admissions_estimates import apply_application_chance, chance_display, load_chance_inputs


class ApplicationChanceTests(unittest.TestCase):
    def setUp(self):
        self.school = {
            "slug": "wisconsin",
            "estimated_admit_chance_percent": 1,
            "estimated_admit_chance_label": "reach",
            "estimated_admit_chance_basis": "Old heuristic",
        }
        _, references = load_chance_inputs(Path(__file__).resolve().parents[1])
        self.reference = references["wisconsin"]

    def test_interview_uses_offer_rate_not_matriculation(self):
        result = apply_application_chance(self.school, {"status": "interviewed"}, self.reference)
        self.assertEqual(chance_display(result), "~50%")
        self.assertIn("298 offers / 593 interviews", result["estimated_admit_chance_basis"])
        self.assertIn("not a California/out-of-state or personalized", result["estimated_admit_chance_basis"])
        self.assertEqual(result["pre_interview_admit_chance"]["estimated_admit_chance_percent"], 1)
        self.assertEqual(len(result["estimated_admit_chance_sources"]), 2)

    def test_rejection_overrides_any_prior_estimate(self):
        result = apply_application_chance(self.school, {"status": "rejected"}, self.reference)
        self.assertEqual(chance_display(result), "0%")
        self.assertEqual(result["estimated_admit_chance_sources"], [])

    def test_unknown_offer_rate_does_not_reuse_preinterview_percent(self):
        result = apply_application_chance(self.school, {"status": "interviewed"}, None)
        self.assertIsNone(result["estimated_admit_chance_percent"])
        self.assertEqual(chance_display(result), "Unknown")

    def test_unreported_school_is_unchanged_and_input_not_mutated(self):
        result = apply_application_chance(self.school, None, self.reference)
        self.assertEqual(chance_display(result), "~1%")
        self.assertNotIn("pre_interview_admit_chance", self.school)

    def test_status_change_and_removal_clear_stale_figures(self):
        interviewed = apply_application_chance(self.school, {"status": "interviewed"}, self.reference)
        rejected = apply_application_chance(interviewed, {"status": "rejected"}, self.reference)
        self.assertEqual(chance_display(rejected), "0%")
        restored = apply_application_chance(rejected, None, self.reference)
        self.assertEqual(chance_display(restored), "~1%")
        self.assertEqual(restored["estimated_admit_chance_basis"], "Old heuristic")
        self.assertEqual(restored["estimated_admit_chance_sources"], [])

    def test_repeated_application_is_idempotent(self):
        result = apply_application_chance(self.school, {"status": "interviewed"}, self.reference)
        self.assertEqual(result, apply_application_chance(result, {"status": "interviewed"}, self.reference))

    def test_invalid_counts_are_rejected(self):
        for offers, interviews in [(2, 1), (0, 0), (-1, 5)]:
            with self.subTest(offers=offers, interviews=interviews), self.assertRaises(ValueError):
                apply_application_chance(self.school, {"status": "interviewed"}, {
                    **self.reference, "offers": offers, "interviews": interviews,
                })

    def test_interview_hold_keeps_baseline_not_postinterview_rate(self):
        result = apply_application_chance(self.school, {"status": "interview_hold"}, self.reference)
        self.assertEqual(chance_display(result), "~1%")
        self.assertEqual(result["estimated_admit_chance_kind"], "interview_hold_heuristic")
        self.assertIn("not an interview invitation", result["estimated_admit_chance_basis"])
        self.assertEqual(result["estimated_admit_chance_sources"], [])
        self.assertEqual(result, apply_application_chance(result, {"status": "interview_hold"}, self.reference))
        self.assertEqual(chance_display(apply_application_chance(result, {"status": "interviewed"}, self.reference)), "~50%")
        self.assertEqual(chance_display(apply_application_chance(result, {"status": "rejected"}, self.reference)), "0%")
        self.assertEqual(apply_application_chance(result, None, None)["estimated_admit_chance_basis"], "Old heuristic")


if __name__ == "__main__":
    unittest.main()
