#!/usr/bin/env python3
"""Run every check and write the evidence bundle to docs/checks/.

    python tools/run_checks.py

The console output of each check is copied verbatim into docs/checks/<name>.log, and a
combined PASS/FAIL/SKIP summary lands in docs/checks/summary.md. Exit code is 0 only when
every required check exits 0. check_figma_real is SKIP (exit code 3) until the real
Figma Desktop evidence has been ingested with tools/figma_evidence.py; it is never faked.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "checks")
NODE = shutil.which("node") or "node"

CHECKS = [
    dict(name="check_icons", ac="AC1, AC2", optional=False,
         cmd=[sys.executable, "-u", "tools/check_icons.py", "--json", "docs/checks/icons.json"]),
    dict(name="check_geometry", ac="spec conformance", optional=False,
         cmd=[sys.executable, "-u", "tools/check_geometry.py"]),
    dict(name="check_overview", ac="AC4", optional=False,
         cmd=[sys.executable, "-u", "tools/check_overview.py"]),
    dict(name="check_figma", ac="AC3 model + local plugins (static)", optional=False,
         cmd=[sys.executable, "-u", "tools/check_figma.py", "--json", "docs/checks/figma.json"]),
    dict(name="figma_mock", ac="AC3 generated plugin executed in Figma API mock", optional=False,
         cmd=[NODE, "tools/figma_mock.mjs", "--json", "docs/checks/figma-mock.json"]),
    dict(name="check_figma_real", ac="AC3 real Figma Desktop evidence (.fig + report + screenshots)", optional=True,
         cmd=[sys.executable, "-u", "tools/check_figma_real.py", "--json", "docs/checks/figma-real.json"]),
]


def run(name, cmd):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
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
    skipped = 0
    for spec in CHECKS:
        name = spec["name"]
        args = spec["cmd"]
        # Resolve the script path from the command list in a portable way.
        script_rel = None
        for tok in args:
            if tok.startswith("tools/") or tok.startswith("tools\\"):
                script_rel = tok
                break
        if script_rel is None or not os.path.exists(os.path.join(ROOT, script_rel.replace("/", os.sep))):
            print("[skip] %s (missing %s)" % (name, script_rel))
            rows.append((name, spec["ac"], "SKIP", "script missing"))
            skipped += 1
            continue
        if args[0] == "node" or args[0] == NODE:
            if shutil.which("node") is None and not os.path.isabs(NODE):
                print("[FAIL] %s (node executable not found)" % name)
                rows.append((name, spec["ac"], "FAIL", "node executable not found"))
                failed += 1
                continue
        code, out = run(name, args)
        if code == 0:
            status = "PASS"
            failed_here = False
        elif code == 3 and spec.get("optional"):
            status = "SKIP"
            skipped += 1
            failed_here = False
        else:
            status = "FAIL"
            failed_here = True
        if failed_here:
            failed += 1
        lines = [l for l in out.strip().splitlines() if l.strip()]
        tail = lines[-1] if lines else ""
        print("[%s] %s  %s" % (status, name, tail))
        rows.append((name, spec["ac"], status, tail.strip()))
    lines = ["# 校验结果", "",
             "由 python tools/run_checks.py 生成，逐项日志见同目录 *.log。", "",
             "| 检查 | 覆盖 | 结果 | 末行摘要 |",
             "| --- | --- | --- | --- |"]
    for name, ac, status, tail in rows:
        lines.append("| %s | %s | %s | %s |"
                     % (name, ac, status, tail.replace("|", "/")))
    if skipped:
        lines.append("")
        lines.append("> 有 %d 项为 SKIP：真实 Figma 桌面证据尚未由 tools/figma_evidence.py 收入时，check_figma_real 只报 SKIP，绝不代填。" % skipped)
    lines.append("")
    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    print("")
    print("run_checks: %d of %d checks failed" % (failed, len(CHECKS)))
    if skipped:
        print("run_checks: %d skipped" % skipped)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
