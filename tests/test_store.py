"""Check the demo's JSON contract and the actions behind its counters."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

from examples import store


class DemoTests(unittest.TestCase):
    def test_fixed_observations(self):
        report = store.build("fixed")
        expected = {
            "account-isolation": dict(foreign_reads=0, foreign_writes=0,
                                      foreign_deletes=0, own_reads=1),
            "ai-budget": dict(unauthenticated_calls=0, over_limit_calls=0, allowed_calls=1),
            "credit-balance": dict(overdrafts=0, denied_calls=0, valid_debits=1),
            "credit-recovery": dict(charges=1, restores=1, balance_before=1, balance_after=1),
            "payment-amount": dict(wrong_amount_grants=0, correct_amount_grants=1),
            "payment-replay": dict(deliveries=2, grants=1, orders=1),
            "refund-replay": dict(requests=2, refunds=1, credit_reversals=1),
            "refund-partial": dict(paid_cents=1000, requested_cents=400, returned_cents=400,
                                   remaining_cents=600, rejected_returns=0),
        }
        checks = report.pop("checks")
        self.assertEqual(report, dict(schema=1, subject="demo-store", revision="fixed", kind="demo"))
        self.assertEqual(checks.keys(), expected.keys())
        for name, counters in expected.items():
            with self.subTest(name=name):
                source = "examples/store.py#" + name.replace("-", "_")
                self.assertEqual(checks[name], dict(source=source, observed=counters))
                for count in checks[name]["observed"].values():
                    self.assertIs(type(count), int)

    def test_cli_faults_change_only_replay_and_revision(self):
        script = Path(__file__).resolve().parents[1] / "examples" / "store.py"
        for mode, grants in (("fixed", 1), ("duplicate", 2), ("missing", 0)):
            with self.subTest(mode=mode):
                result = subprocess.run(
                    [sys.executable, str(script), mode], capture_output=True, text=True, check=True
                )
                self.assertEqual(result.stderr, "")
                expected = store.build("fixed")
                expected["revision"] = mode
                expected["checks"]["payment-replay"]["observed"]["grants"] = grants
                self.assertEqual(json.loads(result.stdout), expected)
                self.assertEqual(store.build(mode), expected)

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            store.build("typo")

    def test_retry_uses_one_reservation_and_respects_limit(self):
        for limit in (1, 2, 3):
            with self.subTest(limit=limit):
                shop = store.Store(credits=1, limit=limit)
                self.assertFalse(shop.generate("owner", provider_down=True))
                self.assertEqual(shop.calls, min(2, limit))
                self.assertEqual(shop.ledger[1:], [("charge", -1), ("restore", 1)])
                self.assertEqual(shop.balance, 1)

    def test_failed_generation_leaves_credit_available(self):
        shop = store.Store(credits=1, limit=5)
        shop.generate("owner", provider_down=True)
        self.assertTrue(shop.generate("owner"))
        self.assertFalse(shop.generate("owner"))
        self.assertEqual(shop.calls, 3)
        self.assertEqual(shop.balance, 0)

    def test_grants_and_partial_refunds_change_balance_once(self):
        shop = store.Store()
        shop.notify("order-1", 999)
        self.assertEqual(shop.balance, 0)
        for _ in range(2):
            shop.notify("order-1", 1000)
            self.assertEqual(shop.balance, 1000)
        for _ in range(2):
            shop.refund("order-1", "first", 400)
            self.assertEqual(shop.balance, 600)
        shop.refund("order-1", "excess", 601)
        self.assertEqual(shop.balance, 600)
        shop.refund("order-1", "second", 600)
        self.assertEqual(shop.balance, 0)
        self.assertEqual(shop.remaining("order-1"), 0)
