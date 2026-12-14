"""Exercise evidence validation, verdicts and the stdin-only check command."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from examples.store import build
from skills.shipready.scripts.checks import RULES, evaluate


CLI = Path(__file__).resolve().parents[1] / "skills" / "shipready" / "scripts" / "shipready.py"


def check(data, *args):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    return subprocess.run([sys.executable, str(CLI), "check", *args],
                          input=raw, capture_output=True, timeout=10)


class RuleTests(unittest.TestCase):
    def test_each_counter_can_block_a_pass(self):
        baseline = build("fixed")
        self.assertEqual(set(baseline["checks"]), set(RULES))
        for name, entry in baseline["checks"].items():
            for counter in entry["observed"]:
                with self.subTest(name=name, counter=counter):
                    doc = build("fixed")
                    doc["checks"][name]["observed"][counter] += 1
                    result = evaluate(doc)
                    self.assertEqual(result["result"], "HOLD")
                    row = result["checks"][name]
                    self.assertEqual(row["status"], "FAIL")
                    self.assertTrue(row["differences"])
                    self.assertTrue(row["next_step"])

    def test_balanced_but_invalid_controls(self):
        doc = build("fixed")
        doc["checks"]["credit-recovery"]["observed"].update(balance_before=0, balance_after=0)
        self.assertEqual(evaluate(doc)["result"], "HOLD")
        for requested in (0, 1000):
            doc = build("fixed")
            doc["checks"]["refund-partial"]["observed"].update(
                requested_cents=requested, returned_cents=requested, remaining_cents=1000 - requested)
            self.assertEqual(evaluate(doc)["result"], "HOLD")

    def test_missing_checks_and_failure_precedence(self):
        doc = build("fixed")
        del doc["checks"]["ai-budget"]
        report = evaluate(doc)
        self.assertEqual(report["result"], "INCOMPLETE")
        self.assertEqual(report["checks"]["ai-budget"]["status"], "UNKNOWN")
        doc["checks"]["payment-replay"]["observed"]["grants"] = 0
        self.assertEqual(evaluate(doc)["result"], "HOLD")

    def test_exclusions_must_cover_a_feature_and_cannot_all_pass(self):
        doc = build("fixed")
        checks = doc["checks"]
        checks["credit-recovery"] = {"excluded": "no-payments"}
        with self.assertRaises(ValueError):
            evaluate(doc)
        checks["credit-recovery"] = {"excluded": "no-credits"}
        with self.assertRaises(ValueError):
            evaluate(doc)
        checks["credit-balance"] = {"excluded": "no-credits"}
        self.assertEqual(evaluate(doc)["result"], "PASS")
        for name, rule in RULES.items():
            checks[name] = {"excluded": "no-" + rule.feature}
        report = evaluate(doc)
        self.assertEqual(report["result"], "INCOMPLETE")
        self.assertTrue(all(row["status"] == "N/A" for row in report["checks"].values()))

    def test_malformed_fields_are_invalid_not_missing(self):
        for value in (True, 1.0, "1", None, -1, 2**53, {}, []):
            with self.subTest(value=value), self.assertRaises(ValueError):
                doc = build("fixed")
                doc["checks"]["payment-replay"]["observed"]["grants"] = value
                evaluate(doc)
        for path, value in [
            (("schema",), True), (("extra",), 0), (("checks", "unknown"), {}),
            (("checks", "ai-budget"), None), (("checks", "ai-budget", "extra"), 0),
            (("checks", "ai-budget", "observed"), {"wrong": 0}),
            (("checks", "ai-budget", "source"), "../test.py#bad"),
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                doc = build("fixed")
                target = doc
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                evaluate(doc)


class CommandTests(unittest.TestCase):
    def test_exit_codes_and_formats(self):
        for mode, code in (("fixed", 0), ("duplicate", 1), ("missing", 1)):
            doc = build(mode)
            run = check(doc, "--json")
            self.assertEqual(run.returncode, code)
            self.assertEqual(json.loads(run.stdout), evaluate(doc))
            self.assertFalse(run.stderr)
        doc = build("fixed")
        doc["checks"] = {}
        run = check(doc)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"DEMO ONLY", run.stdout)
        self.assertIn(b"INCOMPLETE", run.stdout)

    def test_revision_binds_local_evidence_and_rejects_demo(self):
        doc = build("fixed")
        revision = ("--revision", "fixed")
        self.assertEqual(check(doc, *revision).returncode, 3)
        doc["kind"] = "local"
        doc["subject"] = "sample-shop"
        self.assertEqual(check(doc, *revision).returncode, 3)
        for name, entry in doc["checks"].items():
            entry["source"] = f"tests/probes.py#{name.replace('-', '_')}"
        self.assertEqual(check(dict(doc, subject="demo-store"), *revision).returncode, 3)
        self.assertEqual(check(doc).returncode, 3)
        self.assertEqual(check(doc, "--revision", "stale").returncode, 3)
        run = check(doc, *revision)
        self.assertEqual(run.returncode, 0)
        self.assertIn(b"LOCAL TEST EVIDENCE", run.stdout)

    def test_missing_grant_first_and_project_match(self):
        replay = build("missing")["checks"]["payment-replay"]
        replay["source"] = "spec/replay.py#callback"
        doc = dict(schema=1, kind="local", subject="sample", revision="abcd",
                   checks={"payment-replay": replay})
        args = ("--revision", "abcd", "--subject")
        self.assertEqual(check(doc, *args, "another").returncode, 3)
        result = check(doc, *args, "sample")
        self.assertEqual(result.returncode, 1)
        self.assertLess(result.stdout.index(b"## FAIL"), result.stdout.index(b"## UNKNOWN"))
        self.assertIn(b"Expected:", result.stdout)
        self.assertIn(b"grants expected 1, got 0", result.stdout)

    def test_invalid_input_is_never_echoed(self):
        doc = build("fixed")
        doc["revision"] = "private-marker"
        raw = json.dumps(doc).encode()
        for bad in [
            raw[:-1], raw + b"\xff", raw + b" " * 65536,
            raw.replace(b'"schema":', b'"schema": 1, "schema":'),
            raw.replace(b'"grants":', b'"grants": 0, "grants":'),
            raw.replace(b"private-marker", b"private-marker|invalid"),
        ]:
            run = check(bad, "--json")
            self.assertEqual(run.returncode, 3)
            self.assertEqual(run.stdout, b"")
            self.assertTrue(run.stderr)
            self.assertNotIn(b"private-marker", run.stderr)
            self.assertNotIn(b"Traceback", run.stderr)
