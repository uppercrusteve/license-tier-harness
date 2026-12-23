"""tier 判据与 harness 打分器的测试。"""

import json
import os
import tempfile
import unittest

import harness
import tier

HERE = os.path.dirname(os.path.abspath(__file__))


class NormalizeTest(unittest.TestCase):
    def test_alias_folding(self):
        self.assertEqual(tier.normalize("MIT License"), "mit")
        self.assertEqual(tier.normalize("Apache 2.0"), "apache-2.0")
        self.assertEqual(tier.normalize("GPLv3"), "gpl-3.0")
        self.assertEqual(tier.normalize("BSD"), "bsd-3-clause")

    def test_suffix_stripping(self):
        self.assertEqual(tier.normalize("GPL-3.0-or-later"), "gpl-3.0")
        self.assertEqual(tier.normalize("AGPL-3.0-only"), "agpl-3.0")

    def test_unknown_buckets(self):
        for raw in (None, "", "unknown", "NONE", "NOASSERTION", "See README", "   "):
            self.assertEqual(tier.normalize(raw), "unknown", raw)

    def test_case_and_space_insensitive(self):
        self.assertEqual(tier.normalize("  mit  "), "mit")


class TierTest(unittest.TestCase):
    def test_permissive_is_a(self):
        for lic in ("MIT", "Apache-2.0", "BSD-2-Clause", "ISC", "0BSD"):
            self.assertEqual(tier.assess(lic)["tier"], "A", lic)

    def test_weak_copyleft_is_b(self):
        for lic in ("MPL-2.0", "EPL-2.0", "LGPL-2.1"):
            self.assertEqual(tier.assess(lic)["tier"], "B", lic)

    def test_strong_and_unknown_is_c(self):
        for lic in ("GPL-2.0", "AGPL-3.0", "SSPL-1.0", None, "weird-1.0"):
            self.assertEqual(tier.assess(lic)["tier"], "C", lic)

    def test_or_takes_widest(self):
        self.assertEqual(tier.assess("MIT OR GPL-3.0")["tier"], "A")

    def test_and_takes_strictest(self):
        self.assertEqual(tier.assess("MIT AND GPL-3.0")["tier"], "C")

    def test_or_and_mixed(self):
        self.assertEqual(tier.assess("(MIT OR Apache-2.0) AND MPL-2.0")["tier"], "B")

    def test_with_exception_does_not_upgrade(self):
        self.assertEqual(
            tier.assess("GPL-3.0 WITH Classpath-exception-2.0")["tier"], "C"
        )
        self.assertIn(
            "exception", tier.assess("GPL-3.0 WITH Classpath-exception-2.0")["reason"]
        )

    def test_apache_adds_notice_obligation(self):
        self.assertTrue(
            any("NOTICE" in o for o in tier.assess("Apache-2.0")["obligations"])
        )

    def test_unknown_adds_confirm_obligation(self):
        self.assertTrue(any("确认" in o for o in tier.assess(None)["obligations"]))

    def test_copy_allowed_only_for_a(self):
        self.assertTrue(tier.assess("MIT")["copy_allowed"])
        self.assertFalse(tier.assess("MPL-2.0")["copy_allowed"])
        self.assertFalse(tier.assess("GPL-3.0")["copy_allowed"])

    def test_every_tier_has_obligations(self):
        for lic in ("MIT", "MPL-2.0", "GPL-3.0"):
            self.assertTrue(tier.assess(lic)["obligations"])

    def test_reason_names_the_license(self):
        self.assertIn("mit", tier.assess("MIT")["reason"])


class PlanTest(unittest.TestCase):
    def test_worst_tier_wins(self):
        plan = tier.plan(
            [{"repo": "x/1", "license": "MIT"}, {"repo": "x/2", "license": "GPL-3.0"}]
        )
        self.assertEqual(plan["worst_tier"], "C")
        self.assertEqual(plan["verdict"], "review")

    def test_all_permissive_is_ok(self):
        plan = tier.plan([{"repo": "x/1", "license": "ISC"}])
        self.assertEqual(plan["verdict"], "ok")
        self.assertEqual(plan["counts"]["A"], 1)

    def test_empty_item_list_is_still_default(self):
        self.assertEqual(tier.plan([])["worst_tier"], "C")


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = tier.main(argv)
        return code, buf.getvalue()

    def test_a_exits_zero(self):
        self.assertEqual(self.run_cli(["MIT"])[0], 0)

    def test_b_exits_one(self):
        self.assertEqual(self.run_cli(["MPL-2.0"])[0], 1)

    def test_c_exits_two(self):
        self.assertEqual(self.run_cli(["unknown"])[0], 2)

    def test_json_parsable(self):
        _, out = self.run_cli(["AGPL-3.0", "--json"])
        self.assertEqual(json.loads(out)["tier"], "C")


class HarnessTest(unittest.TestCase):
    def test_bundled_fixtures_score_full_marks(self):
        rep = harness.run(os.path.join(HERE, "fixtures", "inventory.json"))
        self.assertEqual(rep["score"], 1.0)
        self.assertTrue(rep["passed"])

    def test_mutated_expectation_drops_score(self):
        data = {
            "threshold": 0.9,
            "cases": [
                {
                    "id": "wrong",
                    "license": "GPL-3.0",
                    "expect_tier": "A",
                    "expect_obligations": ["NOTICE"],
                    "weight": 3,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            rep = harness.run(path)
            self.assertEqual(harness.main([path]), 1)
        self.assertEqual(rep["score"], 0.0)
        self.assertFalse(rep["passed"])

    def test_threshold_override_flips_verdict(self):
        data = {
            "threshold": 0.9,
            "cases": [
                {
                    "id": "half",
                    "license": "MIT",
                    "expect_tier": "A",
                    "expect_obligations": ["NOTICE"],
                    "weight": 1,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "half.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh)
            self.assertFalse(harness.run(path)["passed"])
            self.assertTrue(harness.run(path, threshold=0.1)["passed"])

    def test_empty_cases_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "empty.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"cases": []}, fh)
            with self.assertRaises(ValueError):
                harness.run(path)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            harness.run(os.path.join(HERE, "fixtures", "nope.json"))


if __name__ == "__main__":
    unittest.main()
