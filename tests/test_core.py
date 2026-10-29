import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from research_toolkit_catalog.cli import main
from research_toolkit_catalog.core import describe_project, discover, run_tests, summarize, to_csv, to_latex, to_markdown


def make_project(root, name, passing=True, deps="[]"):
    pkg = name.replace("-", "_")
    base = os.path.join(root, name)
    os.makedirs(os.path.join(base, pkg))
    os.makedirs(os.path.join(base, "tests"))
    files = {
        "pyproject.toml": '[project]\nname = "%s"\nversion = "0.1.0"\ndescription = "Tool %s."\n'
                          'requires-python = ">=3.9"\nlicense = {text = "MIT"}\ndependencies = %s\n\n'
                          '[project.scripts]\n%s = "%s.cli:main"\n' % (name, name, deps, name, pkg),
        "README.md": "# %s\n\n**Does %s things\nwell.**\n" % (name, name),
        "LICENSE": "MIT",
        os.path.join(pkg, "__init__.py"): "# comment\nX = 1\n\nY = 2\n",
        os.path.join("tests", "__init__.py"): "",
        os.path.join("tests", "test_core.py"): "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                                                "        self.assertTrue(%s)\n\n    def test_b(self):\n        pass\n" % passing,
    }
    for rel, text in files.items():
        with open(os.path.join(base, rel), "w", encoding="utf-8") as fh:
            fh.write(text)
    return base


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        make_project(self.root, "alpha-tool")
        make_project(self.root, "beta-tool", passing=False, deps='["requests>=2"]')
        os.makedirs(os.path.join(self.root, "_workspace"))
        self.plan = [{"n": 2, "name": "alpha-tool", "cat": "Data", "desc": "Alpha does data."},
                     {"n": 1, "name": "beta-tool", "cat": "Writing", "desc": "Beta writes."}]

    def tearDown(self):
        self.tmp.cleanup()

    def test_discover_and_describe(self):
        found = [os.path.basename(p) for p in discover(self.root)]
        self.assertEqual(found, ["alpha-tool", "beta-tool"])
        d = describe_project(os.path.join(self.root, "alpha-tool"), self.plan)
        self.assertEqual((d["n"], d["category"], d["tests"], d["loc"], d["cli"]), (2, "Data", 2, 2, ["alpha-tool"]))
        self.assertEqual(d["pitch"], "Does alpha-tool things well.")
        self.assertEqual(d["license"], "MIT")

    def test_run_tests(self):
        ok, ran, _ = run_tests(os.path.join(self.root, "alpha-tool"))
        self.assertEqual((ok, ran), (True, 2))
        self.assertFalse(run_tests(os.path.join(self.root, "beta-tool"))[0])

    def test_renderers(self):
        projects = [describe_project(p, self.plan) for p in discover(self.root)]
        s = summarize(projects)
        self.assertEqual((s["projects"], s["tests"], s["zero_dependency"]), (2, 4, 1))
        md = to_markdown(projects)
        self.assertLess(md.index("[beta-tool]"), md.index("[alpha-tool]"))     # ordered by plan number
        tex = to_latex(projects)
        self.assertIn("\\texttt{alpha-tool}", tex)
        self.assertIn("\\multicolumn{5}{@{}l}{\\textit{Data}}", tex)
        self.assertIn("beta-tool,Writing,Beta writes.", to_csv(projects))

    def test_cli(self):
        pp = os.path.join(self.root, "plan.json")
        with open(pp, "w", encoding="utf-8") as fh:
            json.dump(self.plan, fh)
        with redirect_stdout(io.StringIO()) as buf, redirect_stderr(io.StringIO()) as err:
            code = main([self.root, "--plan", pp, "--run-tests"])
        self.assertEqual(code, 1)
        self.assertIn("Test suites passing: 1 / 2.", buf.getvalue())
        self.assertIn("beta-tool", err.getvalue())


if __name__ == "__main__":
    unittest.main()
