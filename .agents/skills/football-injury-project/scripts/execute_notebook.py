#!/usr/bin/env python3
"""
execute_notebook.py
-------------------
A headless execution utility to run Jupyter notebooks (.ipynb) end-to-end,
capture outputs, render visualization plots, and diagnose cell-level execution errors.

Usage:
    python execute_notebook.py <path/to/notebook.ipynb> [options]

Examples:
    python execute_notebook.py notebooks/injury_prediction.ipynb
    python execute_notebook.py notebooks/injury_prediction.ipynb --timeout 600
    python execute_notebook.py notebooks/injury_prediction.ipynb --output notebooks/executed_project.ipynb
"""

import argparse
import os
import sys
import time


def execute_notebook(notebook_path, output_path=None, timeout=600, kernel_name="python3", cwd=None):
    """
    Execute a Jupyter notebook end-to-end, saving outputs and plots.
    Returns (success: bool, stats: dict).
    """
    try:
        import nbformat
        from nbconvert.preprocessors import ExecutePreprocessor, CellExecutionError
    except ImportError:
        print("Error: 'nbformat' and 'nbconvert' are required. Install via conda or pip.", file=sys.stderr)
        return False, {"error": "Missing dependencies"}

    if not os.path.exists(notebook_path):
        print(f"Error: Notebook not found at: {notebook_path}", file=sys.stderr)
        return False, {"error": "File not found"}

    if output_path is None:
        output_path = notebook_path

    working_dir = cwd if cwd else os.path.dirname(os.path.abspath(notebook_path))
    if not working_dir:
        working_dir = "."

    print(f"Loading notebook: {notebook_path}")
    with open(notebook_path, "r", encoding="utf-8") as f:
        nb = nbformat.read(f, as_version=4)

    ep = ExecutePreprocessor(timeout=timeout, kernel_name=kernel_name)

    t0 = time.time()
    print(f"Executing {len(nb.cells)} cells (timeout={timeout}s, kernel={kernel_name}, cwd='{working_dir}')...")

    try:
        ep.preprocess(nb, {"metadata": {"path": working_dir}})
    except CellExecutionError as e:
        elapsed = time.time() - t0
        print("\n" + "=" * 60, file=sys.stderr)
        print(f"CELL EXECUTION FAILED after {elapsed:.2f}s", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        print(str(e), file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        return False, {
            "error": "CellExecutionError",
            "message": str(e),
            "elapsed_seconds": elapsed
        }
    except Exception as e:
        elapsed = time.time() - t0
        print(f"\nExecution failed with error: {e}", file=sys.stderr)
        return False, {
            "error": str(type(e).__name__),
            "message": str(e),
            "elapsed_seconds": elapsed
        }

    elapsed = time.time() - t0
    print(f"Execution completed successfully in {elapsed:.2f}s!")

    # Save executed notebook
    with open(output_path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)
    print(f"Saved executed notebook with outputs to: {output_path}")

    # Count output statistics
    code_cells = [c for c in nb.cells if c.get("cell_type") == "code"]
    cells_with_output = sum(1 for c in code_cells if c.get("outputs"))
    images_rendered = sum(
        1 for c in code_cells
        for out in c.get("outputs", [])
        if any(mime.startswith("image/") for mime in out.get("data", {}).keys())
    )

    stats = {
        "total_cells": len(nb.cells),
        "code_cells": len(code_cells),
        "cells_with_output": cells_with_output,
        "images_rendered": images_rendered,
        "elapsed_seconds": elapsed,
        "output_path": output_path
    }
    print(f"Stats: {cells_with_output}/{len(code_cells)} code cells produced output, {images_rendered} plots rendered.")
    return True, stats


def main():
    parser = argparse.ArgumentParser(
        description="Execute a Jupyter notebook end-to-end and persist outputs."
    )
    parser.add_argument("notebook", help="Path to .ipynb notebook file")
    parser.add_argument("--output", "-o", default=None, help="Output notebook path (defaults to overwriting input)")
    parser.add_argument("--timeout", "-t", type=int, default=600, help="Per-cell execution timeout in seconds (default: 600)")
    parser.add_argument("--kernel", "-k", default="python3", help="Kernel name (default: python3)")
    parser.add_argument("--cwd", default=None, help="Working directory for notebook execution")

    args = parser.parse_args()
    success, stats = execute_notebook(
        notebook_path=args.notebook,
        output_path=args.output,
        timeout=args.timeout,
        kernel_name=args.kernel,
        cwd=args.cwd
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
