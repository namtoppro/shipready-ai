# ShipReady · DEMO ONLY · HOLD

Scope: `demo-store` at `duplicate`.
This verdict covers supplied observations only. It never authorizes deployment.

| Check | Result | Source or exclusion |
|---|---|---|
| payment-replay | FAIL | `examples/store.py#payment_replay` |
| account-isolation | PASS | `examples/store.py#account_isolation` |
| ai-budget | PASS | `examples/store.py#ai_budget` |
| credit-balance | PASS | `examples/store.py#credit_balance` |
| credit-recovery | PASS | `examples/store.py#credit_recovery` |
| payment-amount | PASS | `examples/store.py#payment_amount` |
| refund-replay | PASS | `examples/store.py#refund_replay` |
| refund-partial | PASS | `examples/store.py#refund_partial` |

## FAIL · payment-replay

Expected: Two deliveries for one order yield exactly one grant.
- grants expected 1, got 2
- Observed: `{"deliveries": 2, "grants": 2, "orders": 1}`
- Next: Check the order key and the transaction that records and grants payment.
