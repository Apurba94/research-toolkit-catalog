"""Command-line interface for research-toolkit-catalog."""
import argparse
import json
import os
import sys

from .core import describe_project, discover, load_plan, run_tests, summarize, to_csv, to_latex, to_markdown


def main(argv=None):
    ap = argparse.ArgumentParser(prog="research-toolkit-catalog",
                                 description="Catalog (and optionally test) every project in a folder.")
    ap.add_argument("root", help="folder containing one sub-folder per project")
    ap.add_argument("--plan", help="JSON list of {n, name, cat, desc} for numbering and categories")
    ap.add_argument("--run-tests", action="store_true", help="execute every project's unittest suite")
    ap.add_argument("-f", "--format", choices=["markdown", "latex", "csv", "json"], default="markdown")
    ap.add_argument("--title", default="Research Automation Toolkit")
    ap.add_argument("-o", "--output")
    args = ap.parse_args(argv)
    plan = load_plan(args.plan)
    projects = [describe_project(p, plan) for p in discover(args.root)]
    if not projects:
        print("no projects (folders with pyproject.toml) under %s" % args.root, file=sys.stderr)
        return 1
    if args.run_tests:
        for p in projects:
            ok, ran, secs = run_tests(p["path"])
            p["tests_passed"], p["tests_ran"] = ok, ran
            print("%-35s %s (%d tests, %.1fs)" % (p["name"], "ok" if ok else "FAILED", ran, secs), file=sys.stderr)
    if args.format == "json":
        out = json.dumps({"summary": summarize(projects), "projects": projects}, indent=2, default=str)
    elif args.format == "latex":
        out = to_latex(projects)
    elif args.format == "csv":
        out = to_csv(projects)
    else:
        out = to_markdown(projects, args.title)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as fh:
            fh.write(out)
    else:
        sys.stdout.write(out)
    s = summarize(projects)
    print("%d projects, %d LOC, %d tests%s" % (s["projects"], s["loc"], s["tests"],
          ", %d/%d suites passing" % (s["tests_passed"], s["tests_run"]) if s["tests_run"] else ""), file=sys.stderr)
    return 1 if args.run_tests and s["tests_passed"] < s["tests_run"] else 0
