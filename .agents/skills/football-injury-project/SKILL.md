---
name: football-injury-project
description: >-
  Guides the creation, execution, and validation of arbitrary football data science projects and storytelling Jupyter notebooks in `notebooks/` using the 15 relational datasets in `datasets/` (covering injury prediction, transfer fee economics, player market valuations, match outcome forecasting, and tactical performance). Enforces academic proposal requirements, 50-50 narrative ratio, sub-100-line cell limits, raw-data pre-inspection, unsupervised learning, supervised benchmarking, explainability, error analysis, and provides utilities to read, inspect, and build notebooks.
---

# Football Analytics & Data Science Project Skill

Use this skill whenever the user requests the creation, inspection, or auditing of a Data Science project or Jupyter Notebook based on the datasets in `datasets/`, with project outputs directed to `notebooks/`.

The specific **aim and research question** for the project are supplied dynamically via the user's prompt across any domain of modern football analytics:
- **Player Health & Injury Risk:** Predicting injury susceptibility, soft-tissue recurrence, severe absences $>28$ days, fixture congestion thresholds, or clustering vulnerability archetypes.
- **Transfer Economics & Valuation:** Forecasting market value trajectories, predicting transfer fees, identifying undervalued talent, or assessing contract expiration risks.
- **Match Outcome & Tactical Modeling:** Predicting match results, goal differentials, home-field advantage, manager impact, or tactical formation effectiveness (e.g. 4-3-3 vs. 3-5-2).
- **In-Game Events & Discipline:** Modeling yellow/red card accumulation, referee leniency patterns, substitution timing, or player stamina depletion.

---

## 1. Dataset Ecosystem & Relational Architecture

The workspace contains 15 interconnected relational tables covering domestic leagues, continental tournaments, clubs, players, matches, and medical logs:

| Domain Area | Key Dataset Files | Analytical Applications & Features |
| :--- | :--- | :--- |
| **Player Health & Availability** | `injuries_v2.csv`, `injuries.csv`, `injury_coverage.csv` | Injury duration (`days_missed`), matches missed, clinical taxonomy, re-injury recurrence, scraping coverage. |
| **Player Biographies & Valuation** | `players.csv`, `player_valuations.csv` | Demographics, positions, foot, height, market value history, contract expiration dates. |
| **Transfer Economics** | `transfers.csv`, `clubs.csv` | Historical transfer fees, originating/destination clubs, net spend, squad size, stadium capacity. |
| **Match Play & Workload** | `appearances.csv`, `game_lineups.csv` | Match-by-match minutes played, goals, assists, cards, starting lineups, bench substitutions. |
| **Match Dynamics & Events** | `games.csv`, `game_events.csv` | Match scores, home/away formations, managers, referees, attendance, second-by-second event logs. |
| **Competitions & Geography** | `competitions.csv`, `club_games.csv`, `countries.csv`, `national_teams.csv` | League tiers, cup tournaments, domestic vs. international fixtures, travel distance. |

---

## 2. Core Operating Principles & Academic Rules

Every generated or edited notebook in `notebooks/` must strictly adhere to the following core rules:

1. **Storytelling & Narrative Balance**:
   - The notebook must tell an engaging, rigorous analytical story, not merely execute code.
   - Maintain an approximate **50% narrative markdown text and 50% executable code** balance (audit target: 40%–65% markdown).
2. **Pre-Cell Context**:
   - **Immediately before every code cell**, include a markdown cell explaining what the code does, why it is necessary, and what questions it addresses.
3. **Strict Cell Size Limit**:
   - Every single code cell must have at most **100 lines of code**. Keep code modular, clean, and well-commented.
4. **Pre-Cleaning Raw Data Demonstration**:
   - Prior to any data cleaning, filtering, or imputation, demonstrate the unadulterated state of the dataset using exploratory inspection functions (`.head()`, `.info()`, `.describe()`, `.isna().sum()`).
5. **Isolated Graph Cells & Analytical Interpretations**:
   - **Each graph must be rendered in its own separate, dedicated code cell.** Never combine multiple unrelated analytical plots into a single monolithic cell.
   - **No Orphan Graphs**: Immediately following each visualization, provide an analytical markdown cell interpreting the domain or statistical insights. If there is nothing insightful to state about a graph, do not plot it.
6. **End-to-End Data Science Lifecycle**:
   - **Problem Framing ("Saving the World"):** Quantify the sporting, financial, or tactical stakes of the research question.
   - **Data Collection & Audit:** Detail data origins, dataset coverage, and scraping methodology (`scraper/scrape_injuries.py` or relational integrity).
   - **Data Cleaning & Anomaly Handling:** Detect corrupt records (inverted dates, negative values, missing data) and apply systematic categorization.
   - **Unsupervised Learning:** Contrast linear vs. non-linear dimensionality reduction (**PCA vs. t-SNE**) and clustering (**K-Means**) rigorously evaluated with **Silhouette Scores** and Elbow curves.
   - **Supervised Learning:** Benchmark baseline linear models vs. tree ensembles and neural networks (preferring clean `scikit-learn` algorithms), including convergence diagnostics (loss vs. iterations curve).
   - **Explainability & Error Analysis:** Feature importances/SHAP, false positive/negative cohorts, and domain-specific failure breakdowns (e.g. the Visibility Spectrum for injuries, valuation error tiers for transfers).
   - **Summary & Future Roadmap:** Operational takeaways and technical roadmap.
7. **English Language Requirement**:
   - All markdown narratives, code comments, variable names, graph titles, axis labels, and analytical interpretations must be authored entirely in English.

---

## 3. Utility Scripts & Developer Tools

The skill provides six dedicated CLI and programmatic utilities in `scripts/`:

### A. Notebook Builder (`scripts/notebook_builder.py`)
Programmatically assemble any arbitrary storytelling notebook, enforcing cell line limits and markdown-code interleaving:
```python
from notebook_builder import NotebookBuilder

nb = NotebookBuilder(title="Custom Project Title", research_question="Your Research Question")
nb.add_pre_cleaning_demo("datasets/players.csv")
nb.add_step(
    explanation="Explain step...",
    code="# python code <= 100 lines\n...",
    interpretation="Interpret output..."
)
# Save and optionally execute in-place
nb.execute("notebooks/custom_project.ipynb", timeout=600)
```
Or scaffold via CLI:
```bash
python .agents/skills/football-injury-project/scripts/notebook_builder.py --init notebooks/<project_name>.ipynb --title "Project Title" --question "Research Question"
```

### B. Headless Notebook Executor (`scripts/execute_notebook.py`)
Headless, programmatically controlled execution of notebooks, diagnosing cell-level errors and saving outputs/plots directly to disk:
```bash
# Execute notebook end-to-end and persist outputs in-place
python .agents/skills/football-injury-project/scripts/execute_notebook.py notebooks/<project_name>.ipynb

# Custom timeout and output destination
python .agents/skills/football-injury-project/scripts/execute_notebook.py notebooks/<project_name>.ipynb --timeout 300 --output notebooks/executed_project.ipynb
```

### C. Dataset Inspector (`scripts/inspect_data.py`)
Quickly query, audit, and profile any dataset in `datasets/` without context window bloat:
```bash
# Column types, missingness, and record counts for any table
python .agents/skills/football-injury-project/scripts/inspect_data.py players.csv --overview
python .agents/skills/football-injury-project/scripts/inspect_data.py games.csv --overview

# Search for specific entities or text across columns
python .agents/skills/football-injury-project/scripts/inspect_data.py players.csv --search "Midfield"

# Check for corrupted records (inverted dates, negative values, duplicates)
python .agents/skills/football-injury-project/scripts/inspect_data.py injuries_v2.csv --corrupt-check
```

### D. Notebook Reader & Rule Auditor (`scripts/read_notebook.py`)
Read, search, outline, and verify rule compliance of any existing or generated notebook:
```bash
# View Table of Contents outline and cell count summary
python .agents/skills/football-injury-project/scripts/read_notebook.py notebooks/<project_name>.ipynb --summary

# Audit rule compliance (<= 100 lines/cell, ~50-50 text ratio, graph isolation)
python .agents/skills/football-injury-project/scripts/read_notebook.py notebooks/<project_name>.ipynb --audit

# Read specific cells without base64 image bloat
python .agents/skills/football-injury-project/scripts/read_notebook.py notebooks/<project_name>.ipynb --cells 0-10
```

### E. Longitudinal Feature Pipeline (`scripts/feature_pipeline.py`)
Modular feature engineering joining match appearances, demographics, and longitudinal records into leakage-free prospective observation cohorts:
```bash
# Generate prospective feature dataset
python .agents/skills/football-injury-project/scripts/feature_pipeline.py --output datasets/sample_features.csv --window 30 --subsample 2500

# View feature summary and distributions
python .agents/skills/football-injury-project/scripts/feature_pipeline.py --summary
```

### F. Model Benchmarker & Error Spectrum Analyzer (`scripts/benchmark_models.py`)
Trains simple `scikit-learn` models (Logistic Regression, Random Forest, HistGradientBoosting, MLPClassifier) with GroupKFold grouped by `player_id`, evaluating predictive performance and error breakdowns:
```bash
# Run benchmarks and evaluate error breakdowns across categories
python .agents/skills/football-injury-project/scripts/benchmark_models.py --data datasets/sample_features.csv --eval-visibility

# Export metrics to JSON
python .agents/skills/football-injury-project/scripts/benchmark_models.py --data datasets/sample_features.csv --output-json benchmark_results.json
```

---

## 4. General Workflow for Any Football Analytics Prompt

When the user specifies any research question on these datasets, execute the end-to-end 5-step lifecycle:

1. **Clarify & Frame Problem Statement**:
   - Identify the target variable (continuous e.g. market value / transfer fee, or classification e.g. injury occurrence / match outcome).
   - Formulate why solving this problem creates sporting, tactical, or financial value ("saving the world").

2. **Inspect Datasets & Formulate Features**:
   - Use `python .agents/skills/football-injury-project/scripts/inspect_data.py` to audit candidate tables across the 15 datasets.
   - Join relevant tables (e.g. `appearances.csv` + `players.csv` + `games.csv` or `transfers.csv`) ensuring strict temporal alignment to prevent data leakage.

3. **Construct the Storytelling Notebook**:
   - Use `NotebookBuilder` or author `notebooks/<notebook_name>.ipynb` ensuring:
     * Pre-cleaning raw data inspection (`.head()`, `.describe()`, `.info()`, `.isna().sum()`).
     * Data cleaning and corrupt record handling.
     * EDA with isolated graph cells and post-plot interpretations.
     * Unsupervised learning: PCA vs. t-SNE and clustering validated with **Silhouette Scores** and Elbow curves.
     * Supervised learning: Baseline vs. Advanced models (preferring clean `scikit-learn` algorithms) with convergence curves.
     * Model explainability (feature importances / partial dependence / SHAP) and in-depth failure analysis.

4. **Execute and Populate Outputs**:
   - Run `python .agents/skills/football-injury-project/scripts/execute_notebook.py notebooks/<notebook_name>.ipynb` to execute all cells end-to-end and render all figures and tables in-place.

5. **Audit and Validate Compliance**:
   - Run `python .agents/skills/football-injury-project/scripts/read_notebook.py notebooks/<notebook_name>.ipynb --audit` to guarantee all workshop constraints are satisfied (`Status: PASSED`) before presenting the results to the user.
