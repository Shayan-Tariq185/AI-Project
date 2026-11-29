"""Public event CLI. Network operations are explicit and use the shared cache."""
import argparse
from datetime import datetime, timezone
import json

from f1_dashboard.event_ingestion import EVENTS, Weekend, status_for
from f1_dashboard.event_records import performance, reconcile, save_prospective
from f1_dashboard.event_sources import PublicSources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "forecast", "reconcile", "performance"))
    parser.add_argument("--event", choices=EVENTS)
    parser.add_argument("--stage", choices=("post_qualifying", "post_grid"), default="post_qualifying")
    parser.add_argument("--cache")
    parser.add_argument("--offline", action="store_true", help="inspect existing captures without network")
    args = parser.parse_args()
    if args.action != "performance" and not args.event:
        parser.error("--event is required for this action")
    sources = PublicSources(args.cache, offline=args.offline)
    try:
        if args.action == "performance":
            result = performance(sources)
        elif args.action == "status":
            result = status_for(sources, args.event, datetime.now(timezone.utc))
        else:
            weekend = Weekend(sources, args.event, result_mode=args.action == "reconcile")
            path, record = (save_prospective(weekend, args.stage) if args.action == "forecast"
                            else reconcile(weekend))
            result = {"path": str(path), "record": record}
        print(json.dumps({"offline": args.offline, "result": result, "providers": sources.calls}, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc), "providers": sources.calls}, indent=2))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
