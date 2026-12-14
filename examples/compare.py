"""Run the three in-memory cases through the CLI and verify their outcomes."""
import json
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / "skills" / "shipready" / "scripts" / "shipready.py"


def compare():
    print("DEMO ONLY   deliveries  orders  grants  result")
    for mode, grants, verdict, code in [
        ("duplicate", 2, "HOLD", 1),
        ("missing", 0, "HOLD", 1),
        ("fixed", 1, "PASS", 0),
    ]:
        data = subprocess.check_output(
            [sys.executable, "-IB", str(HERE / "store.py"), mode], timeout=10)
        run = subprocess.run(
            [sys.executable, "-IB", str(TOOL), "check", "--json"],
            input=data, stdout=subprocess.PIPE, timeout=10)
        report = json.loads(run.stdout)
        row = report["checks"]["payment-replay"]
        obs = row["observed"]
        result = report["result"]
        print(f"{mode:11} {obs['deliveries']:>10} {obs['orders']:>7} {obs['grants']:>7}  {result}")
        if (report["kind"] != "demo" or result != verdict or run.returncode != code
                or obs != dict(deliveries=2, orders=1, grants=grants)
                or row["status"] != ("PASS" if grants == 1 else "FAIL")
                or any(r["status"] != "PASS" for k, r in report["checks"].items()
                       if k != "payment-replay")):
            raise SystemExit(f"Unexpected outcome for {mode}")


if __name__ == "__main__":
    compare()
