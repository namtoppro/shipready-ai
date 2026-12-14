"""Observable outcomes for a local AI storefront. No integration credentials."""

import re
from typing import NamedTuple


class Rule(NamedTuple):
    feature: str
    exact: dict
    extra: tuple
    goal: str
    next_step: str


# A positive control in each scenario prevents "deny everything" implementations
# from looking healthy. Variable balances and amounts are compared below.
RULES = {
    "account-isolation": Rule(
        "accounts", dict(own_reads=1, foreign_reads=0, foreign_writes=0, foreign_deletes=0), (),
        "Only the owner can use the test record.",
        "Check ownership at the data boundary for reads, edits and deletes."),
    "ai-budget": Rule(
        "ai", dict(allowed_calls=1, unauthenticated_calls=0, over_limit_calls=0), (),
        "Only one eligible request reaches the provider.",
        "Check the session and reserve budget before each billable call, including retries."),
    "credit-balance": Rule(
        "credits", dict(valid_debits=1, denied_calls=0, overdrafts=0), (),
        "One debit succeeds. An empty balance prevents the next call.",
        "Make the funds check and debit atomic before provider dispatch."),
    "credit-recovery": Rule(
        "credits", dict(charges=1, restores=1), ("balance_before", "balance_after"),
        "One charge and one reversal restore a positive opening balance.",
        "Reconcile the failed request and key the reversal by its original charge."),
    "payment-amount": Rule(
        "payments", dict(wrong_amount_grants=0, correct_amount_grants=1), (),
        "Only a matching order amount earns a grant.",
        "Compare the confirmed amount with the order on the server before granting."),
    "payment-replay": Rule(
        "payments", dict(deliveries=2, grants=1, orders=1), (),
        "Two deliveries for one order yield exactly one grant.",
        "Check the order key and the transaction that records and grants payment."),
    "refund-replay": Rule(
        "refunds", dict(requests=2, refunds=1, credit_reversals=1), (),
        "Retrying the same refund returns funds and reverses credits once.",
        "Reuse a stable refund key and reconcile the reversal with the ledger."),
    "refund-partial": Rule(
        "refunds", dict(rejected_returns=0),
        ("paid_cents", "requested_cents", "returned_cents", "remaining_cents"),
        "Return only the partial amount, preserve the rest and reject excess.",
        "Calculate the refundable balance from confirmed payments and prior refunds."),
}

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
SOURCE = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*#[A-Za-z0-9_-]+")


class ContractError(ValueError):
    """Only messages from trusted rules may be displayed."""


def require(ok, message="Check the field names, source label and integer counters."):
    if not ok:
        raise ContractError(message)


def evaluate_check(name, entry):
    rule = RULES[name]
    if entry is None:
        return dict(status="UNKNOWN", next_step="Collect this observation on the requested revision.")
    require(type(entry) is dict)
    if set(entry) == {"excluded"}:
        require(entry["excluded"] == "no-" + rule.feature)
        return dict(status="N/A", reason=entry["excluded"])
    require(set(entry) == {"source", "observed"})
    source, obs = entry["source"], entry["observed"]
    require(isinstance(source, str) and len(source) <= 180 and SOURCE.fullmatch(source))
    require(type(obs) is dict and set(obs) == set(rule.exact).union(rule.extra))
    require(all(type(v) is int and 0 <= v <= 2**53-1 for v in obs.values()))
    diffs = [f"{field} expected {want}, got {obs[field]}"
             for field, want in rule.exact.items() if obs[field] != want]
    if name == "credit-recovery":
        if obs["balance_before"] == 0:
            diffs.append("opening balance must be positive")
        if obs["balance_after"] != obs["balance_before"]:
            diffs.append("closing balance differs from opening balance")
    if name == "refund-partial":
        paid, requested = obs["paid_cents"], obs["requested_cents"]
        if not 0 < requested < paid:
            diffs.append("requested amount must be a positive part of the total")
        if obs["returned_cents"] != requested:
            diffs.append("refund differs from request")
        if obs["remaining_cents"] + obs["returned_cents"] != paid:
            diffs.append("remaining plus returned differs from total")
    result = dict(status="FAIL" if diffs else "PASS", source=source, observed=obs)
    if diffs:
        result.update(differences=diffs, next_step=rule.next_step)
    return result


def evaluate(doc, revision=None, subject=None):
    require(type(doc) is dict and set(doc) == {"schema", "kind", "revision", "subject", "checks"})
    require(type(doc["schema"]) is int and doc["schema"] == 1)
    require(doc["kind"] in ("demo", "local"))
    for key in ("subject", "revision"):
        require(isinstance(doc[key], str) and TOKEN.fullmatch(doc[key]))
    if doc["kind"] == "local":
        require(revision and revision == doc["revision"], "Expected local revision is missing or differs.")
        require(subject is None or subject == doc["subject"], "Local project differs.")
        require(doc["subject"] != "demo-store", "Reserved demo subject.")
    else:
        require(revision is None and subject is None and doc["subject"] == "demo-store",
                "Demo evidence cannot be used for a local review.")
    checks = doc["checks"]
    require(type(checks) is dict and set(checks) <= set(RULES))
    require(all(type(x) is dict for x in checks.values()))
    rows = {}
    for key in RULES:
        try:
            rows[key] = evaluate_check(key, checks.get(key))
        except ContractError as error:
            raise ContractError(f"{key}: {error}") from None
    if doc["kind"] == "local":
        require(not any(row.get("source", "").casefold().startswith("examples/store.py#")
                        for row in rows.values()))
    excluded = {RULES[k].feature for k, row in rows.items() if row["status"] == "N/A"}
    for name, row in rows.items():
        if RULES[name].feature in excluded:
            require(row["status"] == "N/A",
                    f"Exclude all or none of the {RULES[name].feature} rows.")
    statuses = {row["status"] for row in rows.values()}
    outcome = "HOLD" if "FAIL" in statuses else (
        "INCOMPLETE" if "UNKNOWN" in statuses or "PASS" not in statuses else "PASS")
    return dict(schema=1, kind=doc["kind"], subject=doc["subject"],
                revision=doc["revision"], result=outcome, checks=rows)
