"""CLI for incident analysis, evaluation, and review artifacts."""

import argparse
import json
import sys
from pathlib import Path

from .engine import analyze, review
from .evidence import read_json, normalize
from .report import markdown


def write_json(data, output):
    content = json.dumps(data, indent=2, allow_nan=False) + "\n"
    if output:
        # Refuse to overwrite evidence or review artifacts.
        with Path(output).open("x") as handle:
            handle.write(content)
    else:
        print(content, end="")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    analyze_cmd = commands.add_parser("analyze", help="Analyze a collected incident bundle")
    analyze_cmd.add_argument("--bundle", required=True, type=Path)
    analyze_cmd.add_argument("--provider", choices=["offline", "openai"], default="offline")
    analyze_cmd.add_argument("--model", help="Explicit hosted model supporting structured outputs")
    analyze_cmd.add_argument("--output", type=Path)

    review_cmd = commands.add_parser("review", help="Record review; never execute actions")
    review_cmd.add_argument("--report", required=True, type=Path)
    review_cmd.add_argument("--report-id", required=True)
    review_cmd.add_argument("--action", required=True)
    review_cmd.add_argument("--reviewer", required=True)
    review_cmd.add_argument("--decision", choices=["approve", "reject"], required=True)
    review_cmd.add_argument("--output", required=True, type=Path)

    assemble_cmd = commands.add_parser("assemble", help="Combine local Kube-Triage and Prometheus exports")
    assemble_cmd.add_argument("--incident-id", required=True)
    assemble_cmd.add_argument("--service", required=True)
    assemble_cmd.add_argument("--observed-at", required=True)
    assemble_cmd.add_argument("--triage", type=Path, required=True)
    assemble_cmd.add_argument("--prometheus", type=Path, required=True)
    assemble_cmd.add_argument("--signals", type=Path)
    assemble_cmd.add_argument("--output", type=Path, required=True)

    render_cmd = commands.add_parser("render", help="Render a verified report as Markdown")
    render_cmd.add_argument("--report", type=Path, required=True)
    render_cmd.add_argument("--output", type=Path)

    evaluate_cmd = commands.add_parser("evaluate", help="Run labeled offline evaluation cases")
    evaluate_cmd.add_argument("--cases", type=Path, default=Path("examples/evaluation.json"))

    args = parser.parse_args(argv)
    try:
        if args.command == "analyze":
            if args.provider == "offline" and args.model:
                parser.error("--model requires --provider openai")
            result = analyze(read_json(args.bundle), provider=args.provider, model=args.model)
            write_json(result, args.output)
            return 0
        if args.command == "review":
            result = review(read_json(args.report), report_id=args.report_id,
                            action=args.action, reviewer=args.reviewer, decision=args.decision)
            write_json(result, args.output)
            return 0
        if args.command == "assemble":
            bundle = {"incident_id": args.incident_id, "service": args.service,
                      "observed_at": args.observed_at, "kube_triage": read_json(args.triage),
                      "prometheus": read_json(args.prometheus),
                      "signals": read_json(args.signals) if args.signals else []}
            normalize(bundle)
            write_json(bundle, args.output)
            return 0
        if args.command == "render":
            content = markdown(read_json(args.report))
            if args.output:
                with args.output.open("x") as handle:
                    handle.write(content)
            else:
                print(content, end="")
            return 0
        cases = read_json(args.cases)
        results = []
        for case in cases:
            result = analyze(case["bundle"])
            top = result["hypotheses"][0]["id"] if result["hypotheses"] else None
            results.append({"case": case["name"], "expected": case["expected_top"],
                            "actual": top, "passed": top == case["expected_top"]})
        passed = sum(r["passed"] for r in results)
        write_json({"passed": passed, "total": len(results), "cases": results}, None)
        return 0 if results and passed == len(results) else 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"Input or IO error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
