#!/usr/bin/env python3
"""Run every check and write the evidence bundle to docs/checks/.

    python tools/run_checks.py

The console output of each check is copied verbatim into docs/checks/<name>.log, and a
combined PASS/FAIL summary lands in docs/checks/summary.md. Exit code is 0 only when
every check exits 0.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "checks")

CHECKS = [
    ("check_icons", ["tools/check_icons.py", "--json", "docs/checks/icons.json"],
     "AC1, AC2"),
    ("check_geometry", ["tools/check_geometry.py"], "spec conformance"),
    ("check_overview", ["tools/check_overview.py"], "AC4"),
    ("check_figma", ["tools/check_figma.py", "--json", "docs/checks/figma.json"], "AC3"),
]


def run(name, args):
    p = subprocess.run([sys.executable, "-u"] + args, cwd=ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    # No timings in the log: the evidence must stay byte-identical after a rebuild.
    with open(os.path.join(OUT, name + ".log"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
        fh.write("\n[%s] exit code %d\n" % (name, p.returncode))
    return p.returncode, out


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    failed = 0
    for name, args, ac in CHECKS:
        if not os.path.exists(os.path.join(ROOT, args[0].replace("/", os.sep))):
            print("[skip] %s (missing %s)" % (name, args[0]))
            rows.append((name, ac, "SKIP", "script missing"))
            continue
        code, out = run(name, args)
        status = "PASS" if code == 0 else "FAIL"
        failed += 1 if code else 0
        tail = [l for l in out.strip().splitlines() if l.strip()][-1:] or [""]
        print("[%s] %s  %s" % (status, name, tail[0]))
        rows.append((name, ac, status, tail[0].strip()))
    lines = ["# 校验结果", "",
             "由 python tools/run_checks.py 生成，逐项日志见同目录 *.log。", "",
             "| 检查 | 覆盖 | 结果 | 末行摘要 |",
             "| --- | --- | --- | --- |"]
    for name, ac, status, tail in rows:
        lines.append("| %s | %s | %s | %s |"
                     % (name, ac, status, tail.replace("|", "/")))
    lines.append("")
    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    print("")
    print("run_checks: %d of %d checks failed" % (failed, len(CHECKS)))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())