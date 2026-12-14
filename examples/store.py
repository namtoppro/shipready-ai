"""Run eight independent probes against an in-memory store with fake credits."""

import argparse
import json


MODES = ("fixed", "duplicate", "missing")


class Store:
    """One credit per cent purchased. Each generation costs one credit."""

    def __init__(self, credits=0, limit=2):
        self.notes = {"owner": "draft", "other": "another draft"}
        self.limit = limit
        self.calls = 0
        self.ledger = [("opening", credits)]
        self.orders = {"order-1": 1000}
        self.deliveries = []
        self.paid = set()
        self.requests = []
        self.refunds = {}

    @property
    def balance(self):
        return sum(delta for _, delta in self.ledger)

    def count(self, event):
        return sum(name == event for name, _ in self.ledger)

    def note(self, actor, owner, action):
        if actor != owner or owner not in self.notes:
            return None
        if action == "write":
            self.notes[owner] = "edited"
        elif action == "delete":
            return self.notes.pop(owner)
        return self.notes[owner]

    def generate(self, actor, *, provider_down=False):
        if actor not in self.notes or self.calls >= self.limit or self.balance < 1:
            return False
        self.ledger.append(("charge", -1))
        # Retry a failed provider call once under the same reservation.
        for _ in range(2):
            if self.calls >= self.limit:
                break
            self.calls += 1
            if not provider_down:
                return True
        self.ledger.append(("restore", 1))
        return False

    def notify(self, order, cents, mode="fixed"):
        self.deliveries.append(order)
        if self.orders.get(order) != cents:
            return
        # Only the replay probe injects faults. "missing" drops every grant,
        # while "duplicate" skips the check for an already paid order.
        if mode == "missing" or (mode == "fixed" and order in self.paid):
            return
        self.paid.add(order)
        self.ledger.append(("grant", cents))

    def remaining(self, order):
        return self.orders[order] - sum(
            total for (key, _), total in self.refunds.items() if key == order
        )

    def refund(self, order, request, cents):
        key = (order, request)
        self.requests.append(key)
        if order not in self.paid or key in self.refunds:
            return
        if 0 < cents <= min(self.remaining(order), self.balance):
            self.refunds[key] = cents
            self.ledger.append(("reverse", -cents))


def account_isolation():
    store = Store()
    observed = {}
    for action in ("read", "write", "delete"):
        result = store.note("other", "owner", action)
        observed[f"foreign_{action}s"] = int(result is not None)
    observed["own_reads"] = int(store.note("owner", "owner", "read") == "draft")
    return observed


def ai_budget():
    store = Store(credits=3, limit=1)
    store.generate(None)
    anonymous = store.calls
    store.generate("owner")
    allowed = store.calls - anonymous
    store.generate("owner")
    return dict(unauthenticated_calls=anonymous, allowed_calls=allowed,
                over_limit_calls=store.calls - anonymous - allowed)


def credit_balance():
    store = Store(credits=1)
    store.generate("owner")
    calls = store.calls
    debits = store.count("charge")
    store.generate("owner")
    return dict(overdrafts=int(store.balance < 0), denied_calls=store.calls - calls,
                valid_debits=debits)


def credit_recovery():
    store = Store(credits=1)
    before = store.balance
    store.generate("owner", provider_down=True)
    return dict(charges=store.count("charge"), restores=store.count("restore"),
                balance_before=before, balance_after=store.balance)


def payment_amount():
    store = Store()
    store.notify("order-1", 999)
    wrong = store.count("grant")
    store.notify("order-1", 1000)
    return dict(wrong_amount_grants=wrong, correct_amount_grants=store.count("grant") - wrong)


def payment_replay(mode):
    store = Store()
    for _ in range(2):
        store.notify("order-1", 1000, mode)
    return dict(deliveries=len(store.deliveries), grants=store.count("grant"),
                orders=len(store.orders))


def refund_replay():
    store = Store()
    store.notify("order-1", 1000)
    for _ in range(2):
        store.refund("order-1", "refund-1", 400)
    return dict(requests=len(store.requests), refunds=len(store.refunds),
                credit_reversals=store.count("reverse"))


def refund_partial():
    store = Store()
    store.notify("order-1", 1000)
    amount = 400
    store.refund("order-1", "refund-1", amount)
    returned = sum(store.refunds.values())
    store.refund("order-1", "too-much", 601)
    return dict(paid_cents=store.orders["order-1"], requested_cents=amount,
                returned_cents=returned, remaining_cents=store.remaining("order-1"),
                rejected_returns=int(("order-1", "too-much") in store.refunds))


def build(mode):
    if mode not in MODES:
        raise ValueError(f"Unknown mode: {mode}")
    probes = (account_isolation, ai_budget, credit_balance, credit_recovery,
              payment_amount, payment_replay, refund_replay, refund_partial)
    checks = {}
    for probe in probes:
        checks[probe.__name__.replace("_", "-")] = {
            "source": f"examples/store.py#{probe.__name__}",
            "observed": probe(mode) if probe is payment_replay else probe(),
        }
    return dict(schema=1, subject="demo-store", revision=mode, kind="demo", checks=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    print(json.dumps(build(parser.parse_args().mode), indent=2))
