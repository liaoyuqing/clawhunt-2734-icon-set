#!/usr/bin/env python3
"""AC3 real-evidence check (run by tools/run_checks.py as check_figma_real).

Without evidence/figma/evidence.json this exits 3 (SKIP): no claim is made that Figma was
run. After tools/figma_evidence.py ingest, it delegates to the same validator and exits 0
only if the .fig, the in-Figma verifier report and the screenshots are all present, hashed,
and consistent with figma/library.json.

    python tools/check_figma_real.py [--json out.json]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import figma_evidence  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    ns = argparse.Namespace(json=args.json)
    code = figma_evidence.cmd_check(ns)
    if code == 3 and args.json:
        # Record an explicit skip result instead of leaving a stale JSON behind.
        import json
        p = args.json if os.path.isabs(args.json) else os.path.join(figma_evidence.ROOT, args.json)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"status": "SKIP", "skipped": True, "passed": False,
                       "reason": "real Figma Desktop evidence has not been ingested yet"}, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
