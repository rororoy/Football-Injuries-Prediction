#!/usr/bin/env python3
"""
inspect_data.py
---------------
Lightweight, dependency-free CLI utility for AI agents to quickly inspect,
query, and profile the football injury datasets using standard library Python (no pandas required).

Usage:
  python inspect_data.py [dataset_name] [options]

Examples:
  python inspect_data.py injuries_v2.csv --overview
  python inspect_data.py injuries_v2.csv --search "hamstring"
  python inspect_data.py injuries_v2.csv --corrupt-check
  python inspect_data.py injury_coverage.csv --overview
"""

import argparse
import csv
import os
import sys
from collections import Counter
from datetime import datetime


def get_dataset_path(name):
    base_dirs = [
        "datasets",
        "../datasets",
        "../../datasets",
        os.path.join(os.path.dirname(__file__), "../../../../datasets"),
        os.path.join(os.path.dirname(__file__), "../../../datasets"),
    ]
    for b in base_dirs:
        candidate = os.path.join(b, name)
        if os.path.exists(candidate):
            return os.path.abspath(candidate)
    return name


def profile_dataset(filepath):
    print("=" * 60)
    print(f"Dataset Profile: {os.path.basename(filepath)}")
    print(f"Absolute Path:  {filepath}")
    print(f"File Size:      {os.path.getsize(filepath) / (1024 * 1024):.2f} MB")
    print("=" * 60)

    total_rows = 0
    header = []
    sample_row = []
    null_counts = Counter()

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            print("File is empty.")
            return

        for row in reader:
            total_rows += 1
            if total_rows == 1:
                sample_row = row
            for idx, val in enumerate(row):
                if idx < len(header):
                    v = val.strip()
                    if not v or v.lower() in ("nan", "null", "none"):
                        null_counts[header[idx]] += 1

    print(f"Total Records: {total_rows:,}")
    print(f"Total Columns: {len(header)}")
    print("\n--- Columns & Types / Samples ---")
    for idx, col in enumerate(header):
        val = sample_row[idx] if idx < len(sample_row) else ""
        nulls = null_counts[col]
        pct = (nulls / total_rows * 100) if total_rows else 0
        print(f" - {col:<20} | Sample: {val[:25]:<25} | Missing: {nulls:,} ({pct:.1f}%)")
    print("=" * 60)


def check_corrupt_records(filepath):
    print("=" * 60)
    print(f"Integrity & Corruption Audit: {os.path.basename(filepath)}")
    print("=" * 60)

    total_rows = 0
    inverted_dates = 0
    neg_days = 0
    extreme_days = 0
    seen_keys = set()
    duplicate_records = 0

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        has_dates = "from_date" in reader.fieldnames and "until_date" in reader.fieldnames
        has_days = "days_missed" in reader.fieldnames
        has_player = "player_id" in reader.fieldnames

        for row in reader:
            total_rows += 1

            # Duplicate check
            if has_player and "from_date" in row:
                key = (row.get("player_id"), row.get("from_date"), row.get("injury_reason", ""))
                if key in seen_keys:
                    duplicate_records += 1
                else:
                    seen_keys.add(key)

            # Inverted dates check
            if has_dates:
                f_str = row.get("from_date", "").strip()
                u_str = row.get("until_date", "").strip()
                if f_str and u_str:
                    try:
                        d_from = datetime.strptime(f_str, "%Y-%m-%d")
                        d_until = datetime.strptime(u_str, "%Y-%m-%d")
                        if d_from > d_until:
                            inverted_dates += 1
                    except ValueError:
                        pass

            # Days missed check
            if has_days:
                d_val = row.get("days_missed", "").strip()
                if d_val:
                    try:
                        days = float(d_val)
                        if days <= 0:
                            neg_days += 1
                        elif days > 730:
                            extreme_days += 1
                    except ValueError:
                        pass

    print(f"Total Rows Checked:                 {total_rows:,}")
    print(f"Inverted Date Ranges (from > until): {inverted_dates:,}")
    print(f"Non-positive Days Missed (<= 0):    {neg_days:,}")
    print(f"Extreme Absence Outliers (> 2 yrs): {extreme_days:,}")
    print(f"Duplicated Player Injury Records:   {duplicate_records:,}")
    print("=" * 60)


def search_dataset(filepath, query, column=None, limit=15):
    print("=" * 60)
    target_desc = f"column '{column}'" if column else "all columns (auto-detect)"
    print(f"Search Query '{query}' in {os.path.basename(filepath)} [{target_desc}]")
    print("=" * 60)

    matches_count = 0
    total_records = 0
    values_counter = Counter()
    matched_cols_counter = Counter()
    numeric_values = []
    numeric_col_name = None

    q_lower = query.lower()

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []

        # Determine target column
        target_col = None
        if column:
            if column not in fieldnames:
                print(f"Error: Column '{column}' not found in {os.path.basename(filepath)}.")
                print(f"Available columns: {', '.join(fieldnames)}")
                return
            target_col = column
        elif "injury_reason" in fieldnames:
            target_col = "injury_reason"

        # Detect potential numeric companion column for summary stats
        for cand in ["days_missed", "market_value_in_eur", "transfer_fee", "minutes_played"]:
            if cand in fieldnames:
                numeric_col_name = cand
                break

        for row in reader:
            total_records += 1
            matched = False

            if target_col:
                val = row.get(target_col, "") or ""
                if q_lower in val.lower():
                    matched = True
                    values_counter[val] += 1
            else:
                for col in fieldnames:
                    val = row.get(col, "") or ""
                    if q_lower in val.lower():
                        matched = True
                        matched_cols_counter[col] += 1
                        display_val = f"[{col}]: {val[:40]}"
                        values_counter[display_val] += 1

            if matched:
                matches_count += 1
                if numeric_col_name:
                    num_str = row.get(numeric_col_name, "").strip()
                    if num_str:
                        try:
                            numeric_values.append(float(num_str))
                        except ValueError:
                            pass

    pct = (matches_count / total_records * 100) if total_records else 0
    print(f"Total Matches Found: {matches_count:,} ({pct:.2f}% of {total_records:,} records)")

    if not target_col and matched_cols_counter:
        print("\nMatches by Column:")
        for col, count in matched_cols_counter.most_common(10):
            print(f" - {col:<25}: {count:,} occurrences")

    print("\nTop Matching Values:")
    for v, c in values_counter.most_common(limit):
        print(f" - {v:<40}: {c:,}")

    if numeric_values and numeric_col_name:
        numeric_values.sort()
        n = len(numeric_values)
        median = numeric_values[n // 2]
        mean = sum(numeric_values) / n
        print(f"\nAssociated '{numeric_col_name}' Statistics for Query Matches:")
        print(f" - Median: {median:,.1f}")
        print(f" - Mean:   {mean:,.1f}")
        print(f" - Min / Max: {numeric_values[0]:,.0f} / {numeric_values[-1]:,.0f}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Quickly inspect and query injury and football datasets without external libraries.")
    parser.add_argument("dataset", nargs="?", default="injuries_v2.csv", help="Filename in datasets/")
    parser.add_argument("--overview", action="store_true", help="Print column profiles and missingness")
    parser.add_argument("--corrupt-check", action="store_true", help="Check for inverted dates, negative days, and duplicates")
    parser.add_argument("--search", "-s", type=str, default=None, help="Search for keyword in dataset")
    parser.add_argument("--column", "-c", type=str, default=None, help="Specific column to search (default: injury_reason or all columns)")
    args = parser.parse_args()

    path = get_dataset_path(args.dataset)
    if not os.path.exists(path):
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    if args.corrupt_check:
        check_corrupt_records(path)
    elif args.search:
        search_dataset(path, args.search, column=args.column)
    else:
        profile_dataset(path)


if __name__ == "__main__":
    main()
