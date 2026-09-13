#!/usr/bin/env python3
"""
feature_pipeline.py
-------------------
A modular, high-performance feature engineering pipeline that:
  1. Standardizes free-text injury reasons into a validated 5-tier clinical taxonomy:
     - Muscle / Soft-Tissue
     - Ligament / Joint
     - Skeletal / Fracture
     - Impact / Contact Knock
     - Illness / Rest
  2. Detects and cleans corrupt records (inverted dates, negative days missed).
  3. Joins player biographies, match appearances, and historical injuries to generate
     prospective longitudinal exposure cohorts without data leakage.
  4. Computes public workload signals (minutes_14d, 30d, 60d, congestion <= 4 days rest,
     ACWR spike ratio, days since prior injury, prior career injuries).

Usage:
    python feature_pipeline.py [options]

Examples:
    python feature_pipeline.py --output datasets/sample_features.csv
    python feature_pipeline.py --window 30 --subsample 2500
    python feature_pipeline.py --summary
"""

import argparse
import os
import sys
import time
import numpy as np
import pandas as pd


def map_injury_taxonomy(reason_str):
    """Map free-text injury reason to standardized 5-tier medical taxonomy."""
    r = str(reason_str).lower()
    if any(w in r for w in ['hamstring', 'muscle', 'muscular', 'thigh', 'calf', 'adductor', 'groin', 'torn muscle', 'quadriceps', 'strain', 'abductor', 'tendon']):
        return 'Muscle / Soft-Tissue'
    elif any(w in r for w in ['cruciate', 'ligament', 'acl', 'mcl', 'ankle sprain', 'knee', 'meniscus', 'joint', 'syndesmosis']):
        return 'Ligament / Joint'
    elif any(w in r for w in ['fracture', 'broken', 'bone', 'metatarsal', 'fibula', 'tibia', 'collarbone', 'toe']):
        return 'Skeletal / Fracture'
    elif any(w in r for w in ['knock', 'contusion', 'bruise', 'hematoma', 'collision', 'head injury', 'concussion']):
        return 'Impact / Contact Knock'
    elif any(w in r for w in ['ill', 'corona', 'virus', 'fitness', 'rest', 'cold', 'infection', 'stomach']):
        return 'Illness / Rest'
    else:
        return 'Other / Unknown'


def clean_injuries(df_inj):
    """Parse dates, detect corrupt records, and standardize medical taxonomy."""
    df = df_inj.copy()
    df['from_date'] = pd.to_datetime(df['from_date'], errors='coerce')
    df['until_date'] = pd.to_datetime(df['until_date'], errors='coerce')

    n_total = len(df)
    n_missing = df['from_date'].isna().sum() + df['until_date'].isna().sum()
    n_inverted = (df['from_date'] > df['until_date']).sum()
    n_non_positive = (df['days_missed'] <= 0).sum()

    print(f"Total raw injury records: {n_total:,}")
    print(f"Missing dates: {n_missing:,} | Inverted dates: {n_inverted:,} | Non-positive days: {n_non_positive:,}")

    clean = df.dropna(subset=['from_date', 'until_date', 'days_missed']).copy()
    clean = clean[(clean['from_date'] <= clean['until_date']) & (clean['days_missed'] > 0)]
    clean['category'] = clean['injury_reason'].apply(map_injury_taxonomy)
    print(f"Clean physical injury records retained: {len(clean):,} ({len(clean)/n_total:.1%})")
    return clean


def generate_prospective_features(data_dir="datasets", exposure_window_days=30, subsample_players=2500, random_seed=42):
    """
    Generate prospective observation windows and public workload features.
    Returns DataFrame of player observation windows.
    """
    t0 = time.time()
    print("Loading source datasets from:", data_dir)

    # 1. Load players
    p_path = os.path.join(data_dir, "players.csv")
    players = pd.read_csv(p_path, usecols=['player_id', 'date_of_birth', 'position', 'height_in_cm', 'market_value_in_eur'])
    players['date_of_birth'] = pd.to_datetime(players['date_of_birth'], errors='coerce')
    players_dict = players.set_index('player_id').to_dict('index')

    # 2. Load appearances
    a_path = os.path.join(data_dir, "appearances.csv")
    appearances = pd.read_csv(a_path, usecols=['player_id', 'date', 'minutes_played'])
    appearances['date'] = pd.to_datetime(appearances['date'])
    appearances = appearances.sort_values(['player_id', 'date'])

    # 3. Load injuries
    i_path = os.path.join(data_dir, "injuries_v2.csv")
    df_raw_inj = pd.read_csv(i_path)
    clean_inj = clean_injuries(df_raw_inj)
    clean_phys_inj = clean_inj[clean_inj['category'] != 'Illness / Rest'].sort_values(['player_id', 'from_date'])

    # Subsample active players
    active_pids = appearances[appearances['date'] >= '2022-01-01']['player_id'].unique()
    print(f"Active players with appearances since 2022: {len(active_pids):,}")

    if subsample_players and subsample_players < len(active_pids):
        np.random.seed(random_seed)
        selected_pids = np.random.choice(active_pids, size=subsample_players, replace=False)
    else:
        selected_pids = active_pids

    obs_dates = pd.date_range('2022-09-01', '2023-11-01', freq='MS')
    print(f"Generating features for {len(selected_pids):,} players across {len(obs_dates)} monthly dates...")

    records = []
    for pid in selected_pids:
        if pid not in players_dict:
            continue
        p_meta = players_dict[pid]
        p_apps = appearances[appearances['player_id'] == pid]
        p_injs = clean_phys_inj[clean_phys_inj['player_id'] == pid]

        for obs_d in obs_dates:
            # Check active competition in preceding 45 days
            recent_apps = p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=45)) & (p_apps['date'] < obs_d)]
            if len(recent_apps) == 0:
                continue

            # Forward target: injury occurrence in [obs_d, obs_d + exposure_window_days]
            future_injs = p_injs[(p_injs['from_date'] >= obs_d) & (p_injs['from_date'] < obs_d + pd.Timedelta(days=exposure_window_days))]
            has_injury = 1 if len(future_injs) > 0 else 0
            injury_cat = future_injs.iloc[0]['category'] if has_injury else 'None'

            # Workload & Congestion
            m14 = p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=14)) & (p_apps['date'] < obs_d)]['minutes_played'].sum()
            m30 = p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=30)) & (p_apps['date'] < obs_d)]['minutes_played'].sum()
            m60 = p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=60)) & (p_apps['date'] < obs_d)]['minutes_played'].sum()
            matches_30 = len(p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=30)) & (p_apps['date'] < obs_d)])

            app_dates = p_apps[(p_apps['date'] >= obs_d - pd.Timedelta(days=30)) & (p_apps['date'] < obs_d)]['date'].values
            congested_count = int(((app_dates[1:] - app_dates[:-1]) / np.timedelta64(1, 'D') <= 4).sum()) if len(app_dates) > 1 else 0
            acwr = (m14 / 14.0) / ((m60 / 60.0) + 1.0)

            # Historical injury track record before obs_d
            past_injs = p_injs[p_injs['from_date'] < obs_d]
            prior_count = len(past_injs)
            prior_muscle = (past_injs['category'] == 'Muscle / Soft-Tissue').sum()
            injs_365 = p_injs[(p_injs['from_date'] >= obs_d - pd.Timedelta(days=365)) & (p_injs['from_date'] < obs_d)]
            days_missed_365 = injs_365['days_missed'].sum()
            days_since = min(max(0, (obs_d - past_injs['until_date'].max()).days), 730) if len(past_injs) > 0 else 730

            # Biographical profile
            dob = p_meta['date_of_birth']
            age = (obs_d - dob).days / 365.25 if pd.notna(dob) else 26.0

            records.append({
                'player_id': pid,
                'obs_date': obs_d,
                'age': age,
                'position': p_meta['position'] if pd.notna(p_meta['position']) else 'Missing',
                'height_in_cm': p_meta['height_in_cm'] if pd.notna(p_meta['height_in_cm']) else 183.0,
                'log_market_value': np.log10((p_meta['market_value_in_eur'] or 0) + 1),
                'minutes_last_14d': m14,
                'minutes_last_30d': m30,
                'minutes_last_60d': m60,
                'matches_last_30d': matches_30,
                'congested_matches_30d': congested_count,
                'workload_spike_ratio': acwr,
                'prior_injuries_career': prior_count,
                'prior_muscle_injuries': prior_muscle,
                'days_missed_prior_365d': days_missed_365,
                'days_since_last_injury': days_since,
                'target_injury_next_30d': has_injury,
                'target_injury_category': injury_cat
            })

    df_out = pd.DataFrame(records)
    elapsed = time.time() - t0
    print(f"Generated {len(df_out):,} observation records in {elapsed:.2f}s!")
    print(f"Forward Injury Rate: {df_out['target_injury_next_30d'].mean():.2%}")
    return df_out


def main():
    parser = argparse.ArgumentParser(
        description="Feature engineering pipeline for prospective football injury prediction."
    )
    parser.add_argument("--data-dir", default="datasets", help="Root directory containing raw datasets")
    parser.add_argument("--window", type=int, default=30, help="Forward exposure window in days (default: 30)")
    parser.add_argument("--subsample", type=int, default=2500, help="Number of active players to sample (0 for all)")
    parser.add_argument("--output", "-o", default="datasets/sample_features.csv", help="Output path for engineered features CSV")
    parser.add_argument("--summary", action="store_true", help="Print feature distribution summary")

    args = parser.parse_args()
    subsample = None if args.subsample == 0 else args.subsample
    df = generate_prospective_features(
        data_dir=args.data_dir,
        exposure_window_days=args.window,
        subsample_players=subsample
    )

    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        df.to_csv(args.output, index=False)
        print(f"Saved feature dataset to: {args.output}")

    if args.summary:
        print("\n=== Feature Dataset Summary ===")
        print(df.describe().round(2))
        print("\nPositional Breakdown:")
        print(df['position'].value_counts())
        print("\nInjury Taxonomy Breakdown among Positives:")
        print(df[df['target_injury_next_30d'] == 1]['target_injury_category'].value_counts())


if __name__ == "__main__":
    main()
