"""Dry-run a rolling deployment against synthetic producer/consumer contracts."""
import argparse
import json
import sys

from rollout_simulator import dry_run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="JSON declaration of services and contracts")
    args = parser.parse_args(argv)
    try:
        with open(args.manifest, encoding="utf-8") as file:
            report = dry_run(json.load(file))
    except (OSError, ValueError, TypeError) as exc:
        print(f"Invalid manifest: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(report["status"] == "blocked")


if __name__ == "__main__":
    sys.exit(main())
