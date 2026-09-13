#!/usr/bin/env python3
"""
notebook_builder.py
-------------------
A modular utility and programmatic builder that enables AI agents to construct
arbitrary, publication-grade Jupyter Notebooks (.ipynb) based on any research question,
while strictly enforcing the workshop constraints:
  - 50-50 narrative-to-code ratio.
  - Mandatory markdown explanation cell before each code cell.
  - Strict limit of <= 100 lines of code per cell.
  - Pre-cleaning inspection (.head(), .describe(), .info()) before data cleaning.
  - Isolated graph cells (one plot per cell) followed by analytical interpretation.

Can be used as a Python library by agents:
    from notebook_builder import NotebookBuilder
    nb = NotebookBuilder("Predicting Hamstring Strain Recurrence", research_question="...")
    nb.add_markdown("# Problem Formulation\n...")
    nb.add_step(
        explanation="Load and inspect the raw dataset before cleaning...",
        code="import pandas as pd\ndf = pd.read_csv('../datasets/injuries_v2.csv')\ndf.head()",
        interpretation="The initial data contains 149k records with missing return dates..."
    )
    nb.save("notebooks/hamstring_recurrence_study.ipynb")

Or via CLI:
    python notebook_builder.py --init "notebooks/project.ipynb" --title "My Title" --question "..."
"""

import argparse
import json
import os
import sys


class NotebookBuilder:
    def __init__(self, title="Data Science Project", research_question=None, author="Data Science Team"):
        self.title = title
        self.research_question = research_question
        self.author = author
        self.cells = []
        self.metadata = {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3"
            },
            "language_info": {
                "name": "python",
                "version": "3.10.0"
            }
        }

        # Initialize header if provided
        if title:
            header_text = f"# {title}\n"
            if research_question:
                header_text += f"### Research Question\n> **{research_question}**\n\n"
            header_text += "---\n*Project Proposal & Storytelling Notebook*\n"
            self.add_markdown(header_text)

    def add_markdown(self, text):
        """Add a markdown narrative cell."""
        text = text.strip()
        if not text:
            return
        self.cells.append({
            "cell_type": "markdown",
            "metadata": {},
            "source": [line + "\n" for line in text.split("\n")]
        })

    def add_code(self, code_str, max_lines=100):
        """Add an isolated code cell with strict line count validation."""
        lines = code_str.strip().split("\n")
        non_empty = [l for l in lines if l.strip()]
        if len(non_empty) > max_lines:
            raise ValueError(
                f"Code cell exceeds constraint: {len(non_empty)} non-empty lines (max allowed: {max_lines}). "
                "Please refactor into smaller modular cells."
            )
        self.cells.append({
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [line + "\n" for line in lines]
        })

    def add_step(self, explanation, code, interpretation=None):
        """
        Add a complete storytelling step:
          1. Pre-cell markdown explanation (what & why).
          2. Code cell (<= 100 lines).
          3. Optional post-cell analytical interpretation (especially for graphs/metrics).
        """
        self.add_markdown(explanation)
        self.add_code(code)
        if interpretation:
            self.add_markdown(interpretation)

    def add_graph_step(self, pre_graph_explanation, graph_code, post_graph_interpretation):
        """
        Add an isolated graph cell enforcing dedicated interpretation.
        Verifies that graph_code contains only a single plot presentation.
        """
        show_count = graph_code.count("plt.show()")
        if show_count > 1:
            raise ValueError(
                f"Graph cell contains {show_count} `plt.show()` calls. "
                "Each visualization must be in its own dedicated cell."
            )
        self.add_markdown(pre_graph_explanation)
        self.add_code(graph_code)
        self.add_markdown(post_graph_interpretation)

    def add_pre_cleaning_demo(self, dataset_path="datasets/injuries_v2.csv"):
        """Utility to add the mandatory pre-cleaning demonstration cells."""
        explanation = (
            "### Demonstrating Raw Data Before Cleaning\n"
            "In accordance with rigorous data science practices, we demonstrate the unadulterated state "
            "of the dataset before executing any filtering, imputation, or transformation. "
            "We inspect raw samples, column types, and missing value profiles."
        )
        code = (
            "import os\n"
            "import pandas as pd\n\n"
            f"raw_path = '../{dataset_path}' if os.path.exists('../{dataset_path}') else '{dataset_path}'\n"
            "df_raw = pd.read_csv(raw_path)\n"
            "print(f'Raw shape: {df_raw.shape[0]:,} rows, {df_raw.shape[1]} columns')\n"
            "display(df_raw.head(8))\n"
            "df_raw.info()\n"
            "display(df_raw.describe())\n"
        )
        interpretation = (
            "#### Takeaways from Raw Inspection\n"
            "- Observed missing values in recovery dates and match counts.\n"
            "- Identified string object representations for timestamps requiring ISO date parsing.\n"
            "- Established baseline data volume before applying integrity filters."
        )
        self.add_step(explanation, code, interpretation)

    def audit(self):
        """Audit notebook contents against workshop rules."""
        md_count = sum(1 for c in self.cells if c["cell_type"] == "markdown")
        code_count = sum(1 for c in self.cells if c["cell_type"] == "code")
        total = md_count + code_count
        ratio = (md_count / total * 100) if total else 0

        issues = []
        for i, cell in enumerate(self.cells):
            if cell["cell_type"] == "code":
                lines = [l for l in "".join(cell["source"]).split("\n") if l.strip()]
                if len(lines) > 100:
                    issues.append(f"Cell {i} (code) exceeds 100 lines ({len(lines)} lines).")
                if i == 0 or self.cells[i - 1]["cell_type"] != "markdown":
                    issues.append(f"Cell {i} (code) lacks a preceding explanation markdown cell.")

        return {
            "total_cells": total,
            "markdown_cells": md_count,
            "code_cells": code_count,
            "markdown_pct": ratio,
            "issues": issues,
            "passed": len(issues) == 0 and (40 <= ratio <= 65)
        }

    def save(self, filepath):
        """Write the formatted notebook to disk."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        content = {
            "cells": self.cells,
            "metadata": self.metadata,
            "nbformat": 4,
            "nbformat_minor": 4
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(content, f, indent=1)

        audit_res = self.audit()
        print(f"Notebook successfully saved to: {filepath}")
        print(f"Total Cells: {audit_res['total_cells']} ({audit_res['markdown_cells']} MD, {audit_res['code_cells']} Code)")
        print(f"Narrative Ratio: {audit_res['markdown_pct']:.1f}% Markdown (Target: ~50-50)")
        if audit_res["issues"]:
            print(f"Warnings/Issues ({len(audit_res['issues'])}):")
            for issue in audit_res["issues"]:
                print(f"  - {issue}")

    def execute(self, filepath, timeout=600, kernel="python3"):
        """Save and execute notebook end-to-end, populating outputs and plots in-place."""
        self.save(filepath)
        try:
            from execute_notebook import execute_notebook
            return execute_notebook(filepath, timeout=timeout, kernel_name=kernel)
        except ImportError:
            # Fallback if imported from elsewhere
            import importlib.util
            script_dir = os.path.dirname(os.path.abspath(__file__))
            exec_path = os.path.join(script_dir, "execute_notebook.py")
            spec = importlib.util.spec_from_file_location("execute_notebook", exec_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.execute_notebook(filepath, timeout=timeout, kernel_name=kernel)


def main():
    parser = argparse.ArgumentParser(description="Programmatically create or scaffold notebook files.")
    parser.add_argument("--init", type=str, help="Initialize a new scaffolded notebook at filepath")
    parser.add_argument("--title", type=str, default="Football Injury Prediction Project", help="Notebook title")
    parser.add_argument("--question", type=str, default="Can historical injury loads predict future severe absence?", help="Research question")
    args = parser.parse_args()

    if args.init:
        nb = NotebookBuilder(title=args.title, research_question=args.question)
        nb.add_pre_cleaning_demo()
        nb.save(args.init)


if __name__ == "__main__":
    main()
