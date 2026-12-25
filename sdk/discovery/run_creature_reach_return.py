"""Check the Rapier outer reach return comparison or execute one fresh role."""

import argparse

import creature_reach_return_contract as study
from run_creature_feedback import run_once


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--route", action="store_true")
    parser.add_argument("--verified-route")
    args = parser.parse_args()
    ok = run_once(args.run, args.route, args.verified_route, study)
    raise SystemExit(0 if ok else 1)
