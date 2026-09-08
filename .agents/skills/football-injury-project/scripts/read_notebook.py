#!/usr/bin/env python3
"""
read_notebook.py
----------------
A lightweight, dependency-free utility to inspect, parse, and read Jupyter
notebooks (.ipynb) cleanly. Designed for AI agents and developers to:
  1. Inspect notebook structure, outlines, and summaries without dumping huge base64 image strings.
  2. Audit compliance with workshop rules (<=100 lines per cell, ~50-50 text/code balance,
     pre-cell markdown explanations, and isolated graph cells).
  3. View specific cells, ranges, or search for text/code across cells.
  4. Extract clean Python code from code cells.

Usage:
  python read_notebook.py <path/to/notebook.ipynb> [options]

Examples:
  python read_notebook.py notebooks/my_project.ipynb --summary
  python read_notebook.py notebooks/my_project.ipynb --audit
  python read_notebook.py notebooks/my_project.ipynb --cells 0-5
  python read_notebook.py notebooks/my_project.ipynb --search "PCA"
  python read_notebook.py notebooks/my_project.ipynb --type code
"""

import argparse
import json
import os
import re
import sys


def load_notebook(filepath):
    """Load and return JSON content of a .ipynb notebook."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Notebook file not found: {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def get_source_text(cell):
    """Return cell source text as a single string."""
    source = cell.get("source", [])
    if isinstance(source, list):
        return "".join(source)
    return str(source)


def clean_output(output, max_text_lines=15):
    """Clean execution output, replacing large base64 media with summary placeholders."""
    out_type = output.get("output_type", "")
    if out_type == "stream":
        text = "".join(output.get("text", []))
        lines = text.strip().split("\n")
        if len(lines) > max_text_lines:
            truncated = "\n".join(lines[:max_text_lines])
            return f"[Stream Output ({len(lines)} lines)]: {truncated}\n... [{len(lines) - max_text_lines} lines truncated]"
        return f"[Stream Output]: {text.strip()}"

    elif out_type in ("display_data", "execute_result"):
        data = output.get("data", {})
        descriptions = []
        for mime, val in data.items():
            if mime.startswith("image/"):
                img_len = len(val) if isinstance(val, str) else len(str(val))
                descriptions.append(f"[{mime.upper()}: base64 encoded ~{img_len} chars]")
            elif mime == "text/plain":
                plain = "".join(val) if isinstance(val, list) else str(val)
                lines = plain.strip().split("\n")
                if len(lines) > max_text_lines:
                    plain = "\n".join(lines[:max_text_lines]) + f"\n... [{len(lines) - max_text_lines} lines truncated]"
                descriptions.append(f"[Result]: {plain}")
            elif mime == "text/html":
                descriptions.append("[HTML Output rendered]")
            else:
                descriptions.append(f"[{mime}]")
        return "\n".join(descriptions)

    elif out_type == "error":
        ename = output.get("ename", "Error")
        evalue = output.get("evalue", "")
        return f"[Error: {ename} - {evalue}]"

    return f"[{out_type}]"


def summarize_notebook(nb):
    """Generate high-level metadata and outline."""
    cells = nb.get("cells", [])
    md_cells = [c for c in cells if c.get("cell_type") == "markdown"]
    code_cells = [c for c in cells if c.get("cell_type") == "code"]

    total = len(cells)
    md_count = len(md_cells)
    code_count = len(code_cells)

    md_ratio = (md_count / total * 100) if total else 0
    code_ratio = (code_count / total * 100) if total else 0

    headers = []
    for idx, cell in enumerate(cells):
        if cell.get("cell_type") == "markdown":
            text = get_source_text(cell)
            for line in text.split("\n"):
                m = re.match(r"^(#{1,6})\s+(.*)", line.strip())
                if m:
                    level = len(m.group(1))
                    title = m.group(2)
                    headers.append((idx, level, title))

    return {
        "total_cells": total,
        "markdown_cells": md_count,
        "code_cells": code_count,
        "markdown_pct": md_ratio,
        "code_pct": code_ratio,
        "headers": headers,
    }


def audit_notebook(nb):
    """
    Audit notebook against workshop rules:
      1. Every code cell <= 100 lines.
      2. Approximately 50-50 text to code ratio.
      3. Pre-cell markdown explanation check.
      4. Single graph per cell check.
    """
    cells = nb.get("cells", [])
    violations = []
    warnings = []

    md_count = 0
    code_count = 0

    graph_keywords = ["plt.show()", "plt.figure", "sns.", "px.", "go.Figure", "plt.plot", "plt.scatter"]

    for idx, cell in enumerate(cells):
        c_type = cell.get("cell_type")
        source = get_source_text(cell)
        lines = [l for l in source.split("\n") if l.strip()]

        if c_type == "markdown":
            md_count += 1
        elif c_type == "code":
            code_count += 1
            # Rule 1: <= 100 lines
            if len(lines) > 100:
                violations.append(
                    f"Cell {idx} (code) exceeds 100 lines ({len(lines)} non-empty lines)."
                )

            # Rule 2: Pre-cell explanation
            if idx == 0 or cells[idx - 1].get("cell_type") != "markdown":
                warnings.append(
                    f"Cell {idx} (code) is not preceded by an explanatory markdown cell."
                )

            # Rule 3: Multiple graphs in single cell
            show_count = source.count("plt.show()")
            if show_count > 1:
                warnings.append(
                    f"Cell {idx} (code) contains {show_count} calls to `plt.show()`. Each graph should be in an isolated cell."
                )

    total = md_count + code_count
    ratio = (md_count / total * 100) if total else 0

    if total > 0 and (ratio < 40 or ratio > 65):
        warnings.append(
            f"Narrative-to-code balance is {ratio:.1f}% Markdown / {100 - ratio:.1f}% Code (target: ~50-50)."
        )

    return {
        "violations": violations,
        "warnings": warnings,
        "passed": len(violations) == 0,
        "stats": {
            "total": total,
            "markdown": md_count,
            "code": code_count,
            "md_ratio": ratio,
        },
    }


def parse_cell_selection(selection_str, max_idx):
    """Parse string like '0-5,8,10-12' into a set of integers."""
    if not selection_str or selection_str.lower() == "all":
        return range(max_idx)

    selected = set()
    parts = selection_str.split(",")
    for part in parts:
        part = part.strip()
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            start = int(start_str.strip())
            end = int(end_str.strip())
            for i in range(max(0, start), min(max_idx, end + 1)):
                selected.add(i)
        elif part.isdigit():
            i = int(part)
            if 0 <= i < max_idx:
                selected.add(i)
    return sorted(list(selected))


def print_cell(idx, cell, show_outputs=True):
    """Pretty print a single cell."""
    c_type = cell.get("cell_type", "unknown")
    source = get_source_text(cell)
    lines = source.strip().split("\n")
    line_count = len(lines)

    header = f"=== [Cell {idx}] ({c_type.upper()}, {line_count} lines) ==="
    print(header)
    print(source.strip())

    if show_outputs and c_type == "code":
        outputs = cell.get("outputs", [])
        if outputs:
            print("\n--- Outputs ---")
            for out in outputs:
                cleaned = clean_output(out)
                if cleaned:
                    print(cleaned)
    print("=" * len(header) + "\n")


def search_notebook(nb, query, case_sensitive=False):
    """Search query across cells and print matching locations."""
    cells = nb.get("cells", [])
    matches = []
    for idx, cell in enumerate(cells):
        source = get_source_text(cell)
        target = source if case_sensitive else source.lower()
        q = query if case_sensitive else query.lower()
        if q in target:
            c_type = cell.get("cell_type", "")
            matches.append((idx, c_type, source))
    return matches


def extract_code(nb, output_file):
    """Extract all code cells into a clean Python script."""
    cells = nb.get("cells", [])
    code_blocks = []
    for idx, cell in enumerate(cells):
        if cell.get("cell_type") == "code":
            source = get_source_text(cell).strip()
            if source:
                code_blocks.append(f"# --- Cell {idx} ---\n" + source + "\n")

    full_script = "\n".join(code_blocks)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(full_script)
    print(f"Extracted {len(code_blocks)} code cells to {output_file}")


def main():
    parser = argparse.ArgumentParser(
        description="Inspect, read, and audit Jupyter Notebooks (.ipynb) cleanly."
    )
    parser.add_argument("path", help="Path to .ipynb notebook file")
    parser.add_argument(
        "--summary", action="store_true", help="Display overview, statistics, and Table of Contents outline"
    )
    parser.add_argument(
        "--audit", action="store_true", help="Audit adherence to project rules (cell sizes, 50-50 balance, graphs)"
    )
    parser.add_argument(
        "--cells", "-c", type=str, default=None, help="Cell index or range to view (e.g. '0-5', '3,7,9', or 'all')"
    )
    parser.add_argument(
        "--type", "-t", choices=["markdown", "code", "all"], default="all", help="Filter cells by type"
    )
    parser.add_argument(
        "--search", "-s", type=str, default=None, help="Search for keyword or pattern across cells"
    )
    parser.add_argument(
        "--no-outputs", action="store_true", help="Omit execution outputs when printing code cells"
    )
    parser.add_argument(
        "--extract-code", type=str, default=None, help="Export all code cells to a standalone .py file"
    )

    args = parser.parse_args()

    try:
        nb = load_notebook(args.path)
    except Exception as e:
        print(f"Error reading notebook: {e}", file=sys.stderr)
        sys.exit(1)

    total_cells = len(nb.get("cells", []))

    if args.summary or (not args.audit and not args.cells and not args.search and not args.extract_code):
        summary = summarize_notebook(nb)
        print("=" * 60)
        print(f"Notebook Summary: {os.path.basename(args.path)}")
        print("=" * 60)
        print(f"Total Cells: {summary['total_cells']}")
        print(f" - Markdown: {summary['markdown_cells']} ({summary['markdown_pct']:.1f}%)")
        print(f" - Code:     {summary['code_cells']} ({summary['code_pct']:.1f}%)")
        print("\n--- Outline (Headers) ---")
        for idx, lvl, title in summary["headers"]:
            indent = "  " * (lvl - 1)
            print(f"{indent}- [Cell {idx}] {title}")
        print("=" * 60)

    if args.audit:
        res = audit_notebook(nb)
        print("\n" + "=" * 60)
        print(f"Project Rule Compliance Audit: {os.path.basename(args.path)}")
        print("=" * 60)
        print(f"Status: {'PASSED' if res['passed'] else 'VIOLATIONS DETECTED'}")
        print(f"Narrative Ratio: {res['stats']['md_ratio']:.1f}% Markdown / {100 - res['stats']['md_ratio']:.1f}% Code")
        if res["violations"]:
            print("\nVIOLATIONS (Must Fix):")
            for v in res["violations"]:
                print(f"  [X] {v}")
        else:
            print("  [✓] All code cells adhere to the <= 100 lines limit.")

        if res["warnings"]:
            print("\nWARNINGS / OBSERVATIONS:")
            for w in res["warnings"]:
                print(f"  [!] {w}")
        else:
            print("  [✓] All cells are preceded by markdown explanations and graphs are isolated.")
        print("=" * 60)

    if args.search:
        matches = search_notebook(nb, args.search)
        print(f"\nFound {len(matches)} cells matching '{args.search}':")
        for idx, c_type, source in matches:
            preview = source.strip().split("\n")[0][:80]
            print(f" - Cell {idx} ({c_type}): {preview}...")

    if args.extract_code:
        extract_code(nb, args.extract_code)

    if args.cells:
        selected_indices = parse_cell_selection(args.cells, total_cells)
        for idx in selected_indices:
            cell = nb["cells"][idx]
            c_type = cell.get("cell_type", "")
            if args.type != "all" and c_type != args.type:
                continue
            print_cell(idx, cell, show_outputs=not args.no_outputs)


if __name__ == "__main__":
    main()
