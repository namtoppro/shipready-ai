# ShipReady AI

**A payment callback arrives twice. Did the customer receive their credits exactly once?**

[한국어](README.ko.md) · [Codex skill](skills/shipready/SKILL.md) · [Observation format](skills/shipready/references/evidence.md) · [Sample report](examples/duplicate.md)

ShipReady is a Codex skill and an offline Python tool for reviewing metered web apps. It connects test results to eight release checks. It catches both double grants and lost grants. If the evidence is missing, it says so.

## Try the same order three ways

From the repository root on macOS or Linux with Python 3.9+, run:

```sh
python3 -IB examples/compare.py
```

| Two deliveries | Orders | Grants | Expected decision |
|---|---:|---:|---|
| Duplicate grant | 1 | 2 | HOLD |
| Missing grant | 1 | 0 | HOLD |
| Fixed handler | 1 | 1 | PASS for this demo |

Each run uses a fresh in-memory store and fake provider. The comparison succeeds when all three results match the table. No packages, keys, database or network access are needed. To inspect one intentional failure, run the following command. Exit code 1 is expected.

```sh
python3 -IB examples/store.py duplicate | python3 -IB skills/shipready/scripts/shipready.py check
```

## Use with Codex

Review the [skill folder](skills/shipready), then copy it into a trusted project's `.agents/skills/` or your personal `~/.agents/skills/`. Keep existing installations intact. In a new session, try:

> $shipready Review our payment callback and credit ledger for the current revision. Show which tests actually ran, what remains unknown and the smallest test that would change your recommendation. Do not edit the app.

The skill guides source review, test design and interpretation. The CLI accepts counters measured by your tests. It does not run the target app, authenticate evidence, or certify a release.

## Use without an agent

1. Get hints from path names. The inventory skips hidden entries, dependency trees and symlinks. It reports broad categories only. A limited walk or a missing hint cannot rule out a feature.
2. Map isolated test observations to the [contract](skills/shipready/references/evidence.md). Never include personal data, secrets or raw logs. Check test provenance and snapshot identity independently.
3. Provide the expected project and revision from your build. Omit `--json` to get Markdown. The bundled partial example intentionally exits 2.

```sh
tool=skills/shipready/scripts/shipready.py
python3 -IB "$tool" inventory .
python3 -IB "$tool" check --subject sample-shop --revision abc1234 --json < examples/partial.json
```

| Decision | Exit | Meaning |
|---|---:|---|
| PASS | 0 | All applicable observations met expectations within this scope. |
| HOLD | 1 | At least one observed outcome failed. |
| INCOMPLETE | 2 | Evidence is missing, or every feature is excluded. |
| Invalid input | 3 | No usable verdict. Check fields and snapshot identity. |

For CI, require a parsed report with the expected local subject, revision and kind as well as a successful exit. Argument errors can exit 2 without producing a report. Demo evidence is labeled separately.

## Checks and limits

- **Accounts** — owner access and account separation for private records.
- **AI spend** — authorized provider use and a hard call budget.
- **Credits** — empty-balance denial and restoration after failed generation.
- **Payments** — amount matching and exactly one grant on replay.
- **Refunds** — replay and partial-refund accounting.

The demo exercises sequential retries. Concurrent transactions, provider delivery, live infrastructure and policy decisions need separate verification. The tool never deploys, bills or refunds anyone.

## Contributing

Run `python3 -B -m unittest discover -s tests -v`. For a new rule, include a passing control, a minimal failing observation, a missing-evidence case and an explanation of which user outcome changes. Share only synthetic examples in issues and pull requests.

MIT licensed. See [LICENSE](LICENSE).
