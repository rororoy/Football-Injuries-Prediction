# Data Science Project & Proposal Guidelines

## 1. Core Purpose
The primary objective of the project proposal is to demonstrate that:
1. The project is heading in the right direction, adhering to established data science standards, and showcasing mastery of relevant modern tools.
2. The Jupyter Notebook tells a cohesive, compelling **story**, rather than just presenting disjointed code blocks.
3. The narrative-to-code balance is approximately **50% markdown text and 50% executable code**.
4. Every step is clearly introduced and motivated before execution, and all outputs, metrics, and plots are thoroughly interpreted for the reader.
5. **No Orphan Graphs**: If there is nothing insightful or analytical to say about a graph, it must not be plotted.
6. The project leverages standard data science foundations while independently demonstrating advanced tooling:
   - Interactive visualizations (e.g., Plotly, seaborn advanced palettes).
   - Specialized data acquisition methods (e.g., custom web scraping with anti-bot rate limiting and checkpointing).
   - Deep learning frameworks (e.g., PyTorch, Keras, FastAI) and gradient-boosted decision trees (e.g., XGBoost, LightGBM, CatBoost).
7. The chosen topic and dataset demonstrate end-to-end mastery across all stages of the data science lifecycle.
8. Add comments to code when it's not trivial.

---

## 2. Required Project Sections

### A. Problem Description & Impact ("I am here to save the world!")
- Define the business and sporting problem clearly: Injuries in elite football cause massive financial loss (millions of euros in wages paid during rehabilitation), degrade tactical team performance, destabilize squad depth, and jeopardize athletes' long-term physical well-being.
- Frame the objective: Predicting injury susceptibility, match absence duration, or recurrence using historical injury data, player workload, and season timelines to enable proactive medical interventions, customized load management, and data-driven squad rotation.

### B. Data Collection
- Document data origins and scraping methodology.
- Detail the custom web scraping architecture from Transfermarkt:
  - Checkpoint tracking (`scraper/checkpoint.json`) for resume capabilities.
  - Randomized request delays with jitter (1.5s - 3.0s) and exponential backoff against HTTP 429/403.
  - Streaming CSV persistence preventing data loss.
  - Target prioritization based on career appearances.
- Detail dataset coverage and provenance (`injuries.csv`, `injuries_v2.csv`, `injury_coverage.csv`).

### C. Data Cleaning & Corrupt Data Identification
- **Mandatory Pre-requisite**: Before performing any cleaning or transformations, inspect and demonstrate the raw dataset state using exploratory inspection functions (`.head()`, `.info()`, `.describe()`, `.isna().sum()`).
- Detect corrupt, anomalous, or inconsistent records:
  - Invalid or reversed date ranges (`from_date` > `until_date`).
  - Implausible absence durations (`days_missed` <= 0 or extreme outliers).
  - Missing match counts (`games_missed` nulls during offseason vs. competitive schedule).
  - Non-physical or illness entries (e.g., "Corona virus", "Rest", "flu") vs. orthopedic/muscular injuries.
  - Duplicate player injury timestamps and overlapping injury spells.
- Apply systematic cleaning, type casting, taxonomy harmonization (mapping hundreds of raw descriptions into standardized categories: Muscle, Ligament, Skeletal/Bone, Illness/Rest, Joint/Tendon), and feature engineering.

### D. Exploratory Data Analysis (EDA) & Unsupervised Learning
- Analyze the dataset from multiple perspectives combining descriptive statistics and unsupervised learning:
  - **Dimensionality Reduction**: Apply and contrast PCA vs. t-SNE (or UMAP) on player feature spaces. Compare explained variance, clustering clarity, and computational characteristics.
  - **Clustering**: Apply unsupervised clustering (e.g., K-Means, DBSCAN, or Agglomerative).
  - **Hyperparameter Tuning & Validation**: Do not choose hyperparameters arbitrarily. Justify cluster count $k$ using the Elbow Method and validate clustering quality using the **Silhouette Score**.
  - **Storytelling Through Clusters**: Interpret cluster profiles—identify the common characteristics of each cluster (e.g., veteran players with recurring soft-tissue injuries vs. young players with contact traumas).
  - Feature distributions, seasonal congestion patterns, and recovery time analysis.

### E. Supervised Learning & Predictive Modeling
- **Baseline Models**: Train standard classical algorithms from scikit-learn (e.g., Logistic Regression, Decision Tree, Random Forest).
- **Advanced Models**: Implement modern high-performance models (e.g., XGBoost, LightGBM) and a Deep Learning architecture (e.g., PyTorch Multi-Layer Perceptron).
- **Proper Validation Strategy**: Prevent data leakage by structuring train/validation/test splits along temporal boundaries or using GroupKFold grouped by `player_id`.
- **In-Depth Training & Convergence Analysis**:
  - Verify training convergence and diagnose overfitting by inspecting learning curves and loss vs. epoch plots.
- **Performance Evaluation**:
  - Evaluate using industry-standard metrics suitable for class imbalance: ROC-AUC, PR-AUC, F1-score, Precision, Recall, and Confusion Matrices.
- **Model Explainability**:
  - Explain decision-making mechanisms using SHAP (SHapley Additive exPlanations) summary plots, feature importances, and dependence plots.
- **Failure & Error Analysis**:
  - Compare algorithms side-by-side: where does one succeed while the other fails?
  - Inspect false positive and false negative cohorts. Investigate whether errors stem from irreducible data noise, missing features (e.g., training load/GPS tracking), or label ambiguities.

### F. Summary & Future Roadmap
- Summarize actionable insights and operational takeaways for sports science departments.
- Highlight project limitations (lack of real-time GPS / biometrics, external pitch factors).
- Outline future goals for the final submission.

---

## 3. Mandatory Project Structure Rules

1. **Graph Isolation**: Each visualization must reside in its own dedicated code cell. Never group multiple separate analytical charts into a single monolithic script cell.
2. **Step-by-Step Explanations**: Every step must contain clear explanatory narrative before execution.
3. **Pre-Cell Context**: Immediately before each code cell, provide a markdown cell stating what the code does and why.
4. **Post-Cell Interpretation**: Immediately after each graph or output cell, provide an analytical markdown interpretation of what the visualization reveals.
5. **Strict Cell Size Limit**: Every code cell must have at most **100 lines of code**. Keep cells modular, focused, and concise.
6. **Pre-Cleaning Inspection**: Before starting any data cleaning code, demonstrate the raw dataset state using inspection functions (`.head()`, `.describe()`, etc.).
7. **Narrative Parity**: Maintain an approximate 50-50 text-to-code ratio throughout the entire project.
