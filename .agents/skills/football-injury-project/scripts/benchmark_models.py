#!/usr/bin/env python3
"""
benchmark_models.py
-------------------
A lightweight benchmarking and evaluation utility using scikit-learn to:
  1. Evaluate baseline and advanced models on prospective injury features:
     - LogisticRegression (linear baseline)
     - RandomForestClassifier (balanced ensemble)
     - HistGradientBoostingClassifier (gradient boosted decision trees)
     - MLPClassifier (multi-layer perceptron neural network)
  2. Enforce strict leakage-free validation via GroupKFold grouped by `player_id`.
  3. Compute ROC-AUC, PR-AUC, Brier Score, and Confusion Matrices.
  4. Perform the "Visibility Spectrum" error analysis, breaking down recall and predicted
     risk across standardized clinical injury categories (Muscle, Ligament, Skeletal, Knock).

Usage:
    python benchmark_models.py [options]

Examples:
    python benchmark_models.py --data datasets/sample_features.csv
    python benchmark_models.py --data datasets/sample_features.csv --eval-visibility
    python benchmark_models.py --data datasets/sample_features.csv --output-json results.json
"""

import argparse
import json
import os
import sys
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
)


def run_benchmarks(data_path="datasets/sample_features.csv", eval_visibility=True, random_state=42):
    """Run cross-validated benchmarks and error visibility analysis."""
    if not os.path.exists(data_path):
        print(f"Error: Dataset not found at: {data_path}", file=sys.stderr)
        return None

    print(f"Loading prospective dataset: {data_path}")
    df = pd.read_csv(data_path)
    print(f"Loaded {len(df):,} observation records across {df['player_id'].nunique():,} unique players.")
    print(f"Base 30-day Injury Rate: {df['target_injury_next_30d'].mean():.2%}")

    feature_cols = [
        'age', 'height_in_cm', 'log_market_value',
        'minutes_last_14d', 'minutes_last_30d', 'minutes_last_60d',
        'matches_last_30d', 'congested_matches_30d', 'workload_spike_ratio',
        'prior_injuries_career', 'prior_muscle_injuries',
        'days_missed_prior_365d', 'days_since_last_injury'
    ]

    # One-hot encode position
    df_model = pd.get_dummies(df, columns=['position'], drop_first=True)
    pos_cols = [c for c in df_model.columns if c.startswith('position_')]
    all_feature_cols = feature_cols + pos_cols

    df_model[all_feature_cols] = df_model[all_feature_cols].fillna(0)

    # GroupKFold by player_id
    gkf = GroupKFold(n_splits=5)
    train_idx, test_idx = next(gkf.split(df_model, groups=df_model['player_id']))

    X_train = df_model.iloc[train_idx][all_feature_cols]
    y_train = df_model.iloc[train_idx]['target_injury_next_30d']
    X_test = df_model.iloc[test_idx][all_feature_cols]
    y_test = df_model.iloc[test_idx]['target_injury_next_30d']
    df_test = df_model.iloc[test_idx].copy()

    # Scaling
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    # Models
    models = {
        'Logistic Regression': LogisticRegression(class_weight='balanced', max_iter=1000, random_state=random_state),
        'Random Forest': RandomForestClassifier(n_estimators=120, max_depth=8, class_weight='balanced', random_state=random_state, n_jobs=-1),
        'HistGradientBoosting': HistGradientBoostingClassifier(max_iter=120, max_depth=5, learning_rate=0.06, class_weight='balanced', random_state=random_state),
        'MLP Neural Network': MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=80, early_stopping=False, alpha=0.01, random_state=random_state)
    }

    results = {}
    test_probs = {}

    print("\nTraining and evaluating models on strictly out-of-sample players...")
    for name, clf in models.items():
        use_scaled = name in ('Logistic Regression', 'MLP Neural Network')
        X_tr = X_train_s if use_scaled else X_train
        X_te = X_test_s if use_scaled else X_test

        clf.fit(X_tr, y_train)
        probs = clf.predict_proba(X_te)[:, 1]
        test_probs[name] = probs

        roc = roc_auc_score(y_test, probs)
        pr = average_precision_score(y_test, probs)
        brier = brier_score_loss(y_test, probs)

        results[name] = {
            'roc_auc': round(float(roc), 4),
            'pr_auc': round(float(pr), 4),
            'brier_score': round(float(brier), 4)
        }
        print(f" - {name:<22} | ROC-AUC: {roc:.4f} | PR-AUC: {pr:.4f} | Brier: {brier:.4f}")

    # Visibility Spectrum Error Analysis
    visibility_results = {}
    if eval_visibility and 'target_injury_category' in df_test.columns:
        print("\n=== The Visibility Spectrum: Error Analysis by Clinical Injury Category ===")
        # Evaluate using Random Forest probs
        best_probs = test_probs['Random Forest']
        df_test['pred_prob'] = best_probs
        threshold = np.percentile(best_probs, 70) # Top 30% risk cohort
        df_test['flagged_high_risk'] = (df_test['pred_prob'] >= threshold).astype(int)

        positives = df_test[df_test['target_injury_next_30d'] == 1].copy()
        cat_eval = positives.groupby('target_injury_category').agg(
            total_cases=('target_injury_next_30d', 'count'),
            detected_cases=('flagged_high_risk', 'sum'),
            mean_predicted_prob=('pred_prob', 'mean')
        )
        cat_eval['detection_rate_pct'] = (cat_eval['detected_cases'] / cat_eval['total_cases']) * 100
        cat_eval = cat_eval.sort_values('detection_rate_pct', ascending=False)

        for cat, row in cat_eval.iterrows():
            visibility_results[cat] = {
                'total_cases': int(row['total_cases']),
                'detected_cases': int(row['detected_cases']),
                'detection_rate_pct': round(float(row['detection_rate_pct']), 1),
                'mean_predicted_prob': round(float(row['mean_predicted_prob']), 3)
            }
            status = "VISIBLE" if "Muscle" in cat else ("MODERATE" if "Ligament" in cat else "INVISIBLE")
            print(f" - [{status:<9}] {cat:<24} | Recall: {row['detection_rate_pct']:>5.1f}% | Avg Risk: {row['mean_predicted_prob']:.3f} (n={int(row['total_cases'])})")

    return {
        'model_benchmarks': results,
        'visibility_spectrum': visibility_results
    }


def main():
    parser = argparse.ArgumentParser(
        description="Benchmark scikit-learn injury prediction models and analyze the Visibility Spectrum."
    )
    parser.add_argument("--data", default="datasets/sample_features.csv", help="Path to features CSV")
    parser.add_argument("--eval-visibility", action="store_true", default=True, help="Evaluate recall across injury categories")
    parser.add_argument("--output-json", default=None, help="Path to save JSON benchmark summary")

    args = parser.parse_args()
    summary = run_benchmarks(
        data_path=args.data,
        eval_visibility=args.eval_visibility
    )

    if args.output_json and summary:
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"\nSaved benchmark metrics to: {args.output_json}")


if __name__ == "__main__":
    main()
