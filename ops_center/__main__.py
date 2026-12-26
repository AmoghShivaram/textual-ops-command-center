"""Command line: `check` prints a table and sets the exit code, `tui` opens the dashboard."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import (
    CheckResult,
    check_service,
    consecutive_failures,
    health_state,
    load_services,
    summarize_services,
)

EXIT_OK = 0
EXIT_NOT_OK = 1
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ops_center", description="Service health command center.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check every service once or several times and print a table")
    check.add_argument("config", help="JSON file with a list of name/url entries")
    check.add_argument("--rounds", type=int, default=3, help="checks per service (default 3)")
    check.add_argument("--timeout", type=float, default=2.0, help="seconds per request (default 2)")

    tui = sub.add_parser("tui", help="open the Textual dashboard")
    tui.add_argument("config", help="JSON file with a list of name/url entries")
    tui.add_argument("--interval", type=float, default=10.0, help="seconds between refreshes")
    tui.add_argument("--timeout", type=float, default=2.0, help="seconds per request")
    return parser


def run_check(config: str, rounds: int, timeout: float) -> int:
    if rounds < 1:
        print("error: --rounds must be at least 1", file=sys.stderr)
        return EXIT_ERROR
    services = load_services(config)
    histories: dict[str, list[bool]] = {s.name: [] for s in services}
    last: dict[str, CheckResult] = {}
    for _ in range(rounds):
        for service in services:
            result = check_service(service, timeout=timeout)
            histories[service.name].append(result.up)
            last[service.name] = result

    print(f"{'SERVICE':<20} {'STATE':<10} {'LATENCY':>9}  DETAIL")
    states = {}
    for service in services:
        result = last[service.name]
        state = health_state(histories[service.name], result.latency_ms)
        states[service.name] = state
        latency = "-" if result.latency_ms is None else f"{result.latency_ms:.0f} ms"
        print(f"{service.name:<20} {state.upper():<10} {latency:>9}  {result.detail}")

    summary = summarize_services({name: last[name].up for name in last})
    print(f"\n{summary['total']} services: {summary['up']} up, {summary['down']} down")
    return EXIT_OK if all(state == "ok" for state in states.values()) else EXIT_NOT_OK


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "check":
            return run_check(args.config, args.rounds, args.timeout)
        from .app import OpsApp

        services = load_services(args.config)
        OpsApp(services, timeout=args.timeout, interval=args.interval).run()
        return EXIT_OK
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
