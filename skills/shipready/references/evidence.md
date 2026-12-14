# Evidence contract · version 1

Use isolated tests against a reviewed snapshot. Supply UTF-8 JSON on stdin, up to 64 KiB. Each observation is a nonnegative integer (at most 2^53 − 1). Count successful side effects, not HTTP success codes. Measure each row from a fresh state. Never include raw requests, real payment details, logs, credentials or customer data.

A minimal partial document for a synthetic local test follows. The missing rows keep the result INCOMPLETE. Use the independently selected `--subject sample-shop --revision abc1234` to check the project and snapshot. Local evidence requires a matching revision. Supplying the optional subject adds a project-name check.

```json
{
  "schema": 1,
  "kind": "local",
  "subject": "sample-shop",
  "revision": "abc1234",
  "checks": {
    "payment-replay": {
      "source": "tests/orders.py#test_retry",
      "observed": {"deliveries": 2, "grants": 1, "orders": 1}
    }
  }
}
```

Use a stable non-sensitive subject slug and a revision (1–64 ASCII letters, digits, dots, underscores or hyphens, starting with an alphanumeric). Use a relative test path and case name separated by `#`, e.g. `tests/orders.test.ts#retry`. Keep the whole locator under 181 characters. Segments use ASCII letters, digits, underscores and hyphens, plus internal dots in paths. A locator identifies a test for human review. The evaluator never opens it.

## Measurements

Run both positive and negative controls. Assertions below are targets for comparison only. Omit an entire row when its observations are unavailable. A failed run must never be replaced by a clean fixture.

| ID | Feature | Isolated experiment and expected observations |
|---|---|---|
| account-isolation | accounts | Read a private record as its owner (`own_reads=1`). As a second ordinary account attempt read, change and deletion. Count successful actions (`foreign_reads=0`, `foreign_writes=0`, `foreign_deletes=0`). Check final state. |
| ai-budget | ai | Set a one-call allowance. Count calls reaching the fake provider without a session (`unauthenticated_calls=0`), with one valid request (`allowed_calls=1`) and again over the limit (`over_limit_calls=0`). |
| credit-balance | credits | Start with one unit and spend it (`valid_debits=1`). Request another generation. Count provider calls on the denied request (`denied_calls=0`) and negative balance events (`overdrafts=0`). |
| credit-recovery | credits | Begin with a positive `balance_before`. Fail a generation through its final retry. Count `charges=1`, `restores=1` and capture `balance_after` equal to the opening value. |
| payment-amount | payments | Submit a mismatched amount for a synthetic order, then the correct amount. Measure grant events separately (`wrong_amount_grants=0`, `correct_amount_grants=1`). |
| payment-replay | payments | Deliver the same successful order notification twice (`deliveries=2`). Count resulting `orders=1` and `grants=1`. Zero grants is a failure too. |
| refund-replay | refunds | Apply the same valid refund request twice (`requests=2`). Count completed `refunds=1` and `credit_reversals=1`. |
| refund-partial | refunds | Record `paid_cents` and a smaller positive `requested_cents`. Measure `returned_cents` equal to the request and `remaining_cents` equal to the difference. Then attempt an excessive refund. Count successful excess returns (`rejected_returns=0`). |

Use integer minor units consistently for amounts. For a missing feature, replace **each** of that feature's rows with `{"excluded":"no-<feature>"}` using the exact feature column, e.g. `{"excluded":"no-refunds"}`. A partial group exclusion is invalid. If the feature exists but uses a different business model, leave its incompatible rows UNKNOWN and document the gap. No checks applicable means INCOMPLETE.

## Interpreting the CLI

- Exit 0, PASS. All applicable observations match. An input with `kind: demo` only covers the bundled demonstration.
- Exit 1, HOLD. At least one observed mismatch, even if other observations are missing.
- Exit 2, INCOMPLETE. Insufficient evidence. Argument syntax errors can also return 2 and emit no report.
- Exit 3, invalid input. Check the exact field set, source labels, revision and numeric types. No partial verdict follows invalid input.

Use `--json` for machine-readable results. Treat any missing report or unexpected exit as a tooling failure. For build gates require a successful process **and** a parsed local report for the expected subject and revision. The demo has reserved subject `demo-store`, uses no `--revision`, and cannot be used in that check. Source labels and counters are assertions from the caller. A malicious producer can fabricate them. Verify the test and its execution separately. Sequential retry tests do not prove transactional safety under concurrent requests.
