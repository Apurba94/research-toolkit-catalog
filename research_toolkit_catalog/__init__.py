"""Index, test and catalog a collection of research-tool projects for papers and READMEs."""
from .core import discover, describe_project, run_tests, summarize, to_markdown, to_latex, to_csv

__version__ = "0.1.0"
__all__ = ["discover", "describe_project", "run_tests", "summarize", "to_markdown", "to_latex", "to_csv"]
