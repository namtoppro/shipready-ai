"""ShipReady: assess observations from isolated storefront tests."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checks import ContractError, RULES, evaluate
from inventory import scan


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field")
    return result


def markdown(report):
    kind = "DEMO ONLY" if report["kind"] == "demo" else "LOCAL TEST EVIDENCE"
    lines = [f"# ShipReady · {kind} · {report['result']}", "",
             f"Scope: `{report['subject']}` at `{report['revision']}`.",
             "This verdict covers supplied observations only. It never authorizes deployment.", "",
             "| Check | Result | Source or exclusion |",
             "|---|---|---|"]
    details = []
    priority = {"FAIL": 0, "UNKNOWN": 1, "PASS": 2, "N/A": 3}
    rows = sorted(report["checks"].items(), key=lambda pair: priority[pair[1]["status"]])
    for key, item in rows:
        where = item.get("source", item.get("reason", "missing"))
        lines.append(f"| {key} | {item['status']} | `{where}` |")
        if item["status"] in ("FAIL", "UNKNOWN"):
            details.extend(["", f"## {item['status']} · {key}", "", "Expected: " + RULES[key].goal])
            details.extend("- " + message for message in item.get("differences", []))
            if item.get("observed"):
                details.append("- Observed: `" + json.dumps(item["observed"], sort_keys=True) + "`")
            details.append("- Next: " + item["next_step"])
    return "\n".join(lines + details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    inventory = subs.add_parser("inventory", help="Collect path hints only")
    inventory.add_argument("root", type=Path)
    check = subs.add_parser("check", help="Read a single JSON document from stdin")
    check.add_argument("--revision", help="Expected revision, required for local evidence")
    check.add_argument("--subject", help="Expected local project slug")
    check.add_argument("--json", action="store_true", help="Output structured results")
    args = parser.parse_args()
    try:
        if args.command == "inventory":
            print(json.dumps(scan(args.root), sort_keys=True))
            return 0
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("Input size")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
        report = evaluate(data, args.revision, args.subject)
        print(json.dumps(report, indent=2) if args.json else markdown(report))
        return {"PASS": 0, "HOLD": 1, "INCOMPLETE": 2}[report["result"]]
    except ContractError as error:
        print(f"Invalid evidence. {error}", file=sys.stderr)
        return 3
    except (OSError, ValueError, RecursionError):
        print("Invalid input. Check the root, evidence contract and expected revision.",
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
