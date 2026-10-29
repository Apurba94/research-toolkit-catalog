# research-toolkit-catalog

**Index, test and describe a whole collection of research-tool projects in one command, and export
the overview as Markdown for a README, LaTeX for a paper appendix, CSV or JSON.**

Part of the *Research Automation Toolkit*: 100 open tools for daily research work. This is project
number 100, the one that catalogs the other 99.

## Why

A collection of many small tools is only useful if people can see what exists, and a paper describing
it needs accurate, current numbers (how many tools, lines of code, tests, dependencies, whether every
test suite passes). Collecting those by hand goes stale immediately; generating them from the projects
themselves keeps the README and the manuscript table in sync with the code.

## Features

- Discovers every sub-folder with a `pyproject.toml`; reads name, version, description, licence,
  Python requirement, dependencies and console scripts (TOML via `tomllib`, regex fallback)
- README pitch (first bold paragraph), counts of non-comment code lines and `test_` functions
- Optional plan file (`[{n, name, cat, desc}]`) for numbering, categories and curated descriptions
- `--run-tests` executes each project's unittest suite in a subprocess and reports pass/fail
- Outputs: Markdown (summary, per-category table, full list), LaTeX `longtable` grouped by category,
  CSV, JSON; exit code 1 if any suite fails

## Usage

```bash
pip install .
research-toolkit-catalog "D:/Upload next to Github" --plan "D:/Upload next to Github/_workspace/plan.json" \
    --run-tests -o CATALOG.md
research-toolkit-catalog ../ --plan plan.json -f latex -o toolkit_table.tex
research-toolkit-catalog ../ -f csv -o toolkit.csv
```

## Testing

```bash
python -m unittest discover -s tests -t .
```

## License

MIT (c) JANIN A APURBA
