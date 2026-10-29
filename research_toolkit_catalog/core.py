"""Projects are folders with a pyproject.toml. Metadata comes from pyproject, README and an optional plan file
(list of {n, name, cat, desc}); code size and test counts are measured, tests can be executed."""
import csv
import io
import json
import os
import re
import subprocess
import sys

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def _pyproject(path):
    text = _read(path)
    if tomllib is not None:
        try:
            data = tomllib.loads(text).get("project", {})
            return {"name": data.get("name", ""), "version": data.get("version", ""),
                    "description": data.get("description", ""), "license": (data.get("license") or {}).get("text", ""),
                    "requires_python": data.get("requires-python", ""), "dependencies": data.get("dependencies", []),
                    "scripts": list((data.get("scripts") or {}).keys())}
        except (tomllib.TOMLDecodeError, AttributeError):
            pass
    get = lambda k: (re.search(r'^%s\s*=\s*"([^"]*)"' % re.escape(k), text, re.M) or [None, ""])[1]
    deps = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, re.M | re.S)
    return {"name": get("name"), "version": get("version"), "description": get("description"), "license": "",
            "requires_python": get("requires-python"),
            "dependencies": re.findall(r'"([^"]+)"', deps.group(1)) if deps else [], "scripts": []}


def discover(root):
    """Project folders (direct children of root containing pyproject.toml), sorted by name."""
    out = []
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d)
        if os.path.isdir(p) and not d.startswith(("_", ".")) and os.path.isfile(os.path.join(p, "pyproject.toml")):
            out.append(p)
    return out


def _count_code(folder, skip_tests=True):
    files = lines = 0
    for dp, dns, fns in os.walk(folder):
        dns[:] = [d for d in dns if not d.startswith(".") and d != "__pycache__" and not (skip_tests and d == "tests")]
        for fn in fns:
            if fn.endswith(".py"):
                files += 1
                lines += sum(1 for l in _read(os.path.join(dp, fn)).splitlines() if l.strip() and not l.strip().startswith("#"))
    return files, lines


def describe_project(path, plan=None):
    meta = _pyproject(os.path.join(path, "pyproject.toml"))
    name = meta["name"] or os.path.basename(path)
    readme_path = os.path.join(path, "README.md")
    readme = _read(readme_path) if os.path.exists(readme_path) else ""
    pitch = re.search(r"^\*\*(.+?)\*\*", readme, re.M | re.S)
    tests_dir = os.path.join(path, "tests")
    n_tests = 0
    if os.path.isdir(tests_dir):
        for dp, _, fns in os.walk(tests_dir):
            for fn in fns:
                if fn.startswith("test") and fn.endswith(".py"):
                    n_tests += len(re.findall(r"^\s*def test_\w+\(", _read(os.path.join(dp, fn)), re.M))
    files, loc = _count_code(path)
    entry = next((p for p in (plan or []) if p.get("name") == name), {})
    return {"n": entry.get("n"), "name": name, "category": entry.get("cat", "Uncategorized"),
            "description": entry.get("desc") or meta["description"], "pitch": " ".join(pitch.group(1).split()) if pitch else "",
            "version": meta["version"], "license": meta["license"], "python": meta["requires_python"],
            "dependencies": meta["dependencies"], "cli": meta["scripts"], "py_files": files, "loc": loc,
            "tests": n_tests, "has_readme": bool(readme), "has_license": os.path.exists(os.path.join(path, "LICENSE")),
            "git": os.path.isdir(os.path.join(path, ".git")), "path": path, "tests_passed": None}


def run_tests(path, timeout=300):
    """Run the project's unittest suite in a subprocess; returns (passed: bool, ran: int, seconds)."""
    import time
    t0 = time.time()
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=path,
                       capture_output=True, text=True, timeout=timeout)
    m = re.search(r"Ran (\d+) tests?", r.stderr)
    return r.returncode == 0, int(m.group(1)) if m else 0, round(time.time() - t0, 2)


def load_plan(path):
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def summarize(projects):
    cats = {}
    for p in projects:
        c = cats.setdefault(p["category"], {"projects": 0, "loc": 0, "tests": 0})
        c["projects"] += 1
        c["loc"] += p["loc"]
        c["tests"] += p["tests"]
    return {"projects": len(projects), "loc": sum(p["loc"] for p in projects), "tests": sum(p["tests"] for p in projects),
            "zero_dependency": sum(1 for p in projects if not p["dependencies"]),
            "with_cli": sum(1 for p in projects if p["cli"]), "git_repos": sum(1 for p in projects if p["git"]),
            "tests_passed": sum(1 for p in projects if p["tests_passed"]),
            "tests_run": sum(1 for p in projects if p["tests_passed"] is not None), "by_category": cats}


def _order(projects):
    return sorted(projects, key=lambda p: (p["n"] is None, p["n"] or 0, p["name"]))


def to_markdown(projects, title="Research Automation Toolkit"):
    s = summarize(projects)
    out = ["# %s" % title, "",
           "%d projects, %d lines of code, %d unit tests; %d with no third-party dependencies, %d with a CLI." % (
               s["projects"], s["loc"], s["tests"], s["zero_dependency"], s["with_cli"]), ""]
    if s["tests_run"]:
        out += ["Test suites passing: %d / %d." % (s["tests_passed"], s["tests_run"]), ""]
    out += ["| Category | Projects | LOC | Tests |", "|---|---|---|---|"]
    out += ["| %s | %d | %d | %d |" % (c, v["projects"], v["loc"], v["tests"]) for c, v in s["by_category"].items()]
    out += ["", "| # | Project | Category | Description | LOC | Tests |", "|---|---|---|---|---|---|"]
    for p in _order(projects):
        status = "" if p["tests_passed"] is None else (" ok" if p["tests_passed"] else " FAIL")
        out.append("| %s | [%s](%s/) | %s | %s | %d | %d%s |" % (
            "%03d" % p["n"] if p["n"] else "", p["name"], p["name"], p["category"], p["description"].replace("|", "/"),
            p["loc"], p["tests"], status))
    return "\n".join(out) + "\n"


def _tex(s):
    return re.sub(r"([&%$#_{}])", r"\\\1", s).replace("~", r"\textasciitilde{}")


def to_latex(projects, caption="Overview of the toolkit", label="tab:toolkit"):
    """longtable + booktabs table for a paper appendix, grouped by category."""
    out = ["% requires \\usepackage{longtable,booktabs}",
           "\\begin{longtable}{@{}rp{0.22\\linewidth}p{0.48\\linewidth}rr@{}}",
           "\\caption{%s}\\label{%s}\\\\" % (_tex(caption), label), "\\toprule",
           "\\# & Tool & Purpose & LOC & Tests \\\\", "\\midrule", "\\endfirsthead",
           "\\toprule \\# & Tool & Purpose & LOC & Tests \\\\ \\midrule", "\\endhead"]
    ordered = _order(projects)
    cat_rank = {}
    for p in ordered:
        cat_rank.setdefault(p["category"], len(cat_rank))     # categories in order of first appearance
    current = None
    for p in sorted(ordered, key=lambda p: cat_rank[p["category"]]):
        if p["category"] != current:
            current = p["category"]
            out.append("\\multicolumn{5}{@{}l}{\\textit{%s}} \\\\" % _tex(current))
        out.append("%s & \\texttt{%s} & %s & %d & %d \\\\" % (p["n"] or "", _tex(p["name"]), _tex(p["description"]),
                                                             p["loc"], p["tests"]))
    s = summarize(projects)
    out += ["\\midrule", "& \\textbf{Total} & %d projects & %d & %d \\\\" % (s["projects"], s["loc"], s["tests"]),
            "\\bottomrule", "\\end{longtable}"]
    return "\n".join(out) + "\n"


def to_csv(projects):
    buf = io.StringIO()
    cols = ["n", "name", "category", "description", "version", "license", "python", "loc", "py_files", "tests",
            "tests_passed", "cli", "dependencies"]
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for p in _order(projects):
        w.writerow([";".join(p[c]) if isinstance(p[c], list) else ("" if p[c] is None else p[c]) for c in cols])
    return buf.getvalue()
