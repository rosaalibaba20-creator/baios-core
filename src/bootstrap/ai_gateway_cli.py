"""CLI for running synthetic A1 evaluations and inspecting AI Gateway policy status."""

import argparse
import json
from dataclasses import asdict

from core.ai_gateway import AIGateway, default_a1_synthetic_cases, evaluate_a1_gateway


def main(argv: list[str] | None = None) -> int:
    """Run AI Gateway evaluation or status check and emit JSON."""
    parser = argparse.ArgumentParser(description="Inspect and evaluate the BAIOS Product AI Gateway")
    parser.add_argument("command", choices=("evaluate", "status"))
    args = parser.parse_args(argv)

    gateway = AIGateway()
    if args.command == "status":
        print(json.dumps(asdict(gateway.metrics()), ensure_ascii=False))
        return 0

    report = evaluate_a1_gateway(gateway, default_a1_synthetic_cases())
    payload = asdict(report)
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
