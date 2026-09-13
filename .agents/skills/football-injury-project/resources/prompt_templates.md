# Storytelling & Narrative Prompt Templates

This resource provides boilerplate narrative patterns and analytical interpretations to uphold the **50-50 text-to-code balance** and ensure every code cell is preceded by an explanation and followed by insightful interpretations.

---

## 1. Problem Framing ("Saving the World") Narrative Template

```markdown
# Predicting Elite Football Injuries: Preserving Athlete Longevity and Squad Health

### 1. The Global Challenge and Domain Impact
In modern professional football, player injuries represent a multi-billion dollar crisis that affects athletic health, team competitiveness, and club financial viability. Elite European clubs sustain an average of 50 injuries per squad each season, translating to roughly 12% squad unavailability at any given moment. The economic fallout is staggering: top-flight clubs lose an estimated €10M–€40M annually in wages paid to sidelined athletes, not accounting for prize money and broadcasting revenue lost from suboptimal sporting results.

Beyond the balance sheet, recurring soft-tissue and ligament traumas inflict long-term degenerative damage on athletes' physical careers. Traditional sports medicine has historically operated reactively—diagnosing injuries after trauma occurs and administering post-hoc rehabilitation. 

### 2. Our Mission and Machine Learning Objective
We are here to fundamentally transition injury risk management from **reactive treatment to proactive prevention**. By engineering an end-to-end data science system using over 149,000 historical injury records from Transfermarkt, this project aims to:
1. Identify high-risk physiological and scheduling patterns (congested fixture calendars, rapid load spikes, age-related susceptibility).
2. Uncover latent player risk archetypes using unsupervised dimensionality reduction (PCA vs. t-SNE) and cluster analysis.
3. Build robust supervised prediction models (gradient-boosted trees and deep neural networks) to forecast severe absence spells.
4. Provide interpretable explanations via SHAP values, giving medical directors and coaching staffs actionable indicators to tailor training volumes and prevent avoidable breakdowns.
```

---

## 2. Pre-Cleaning Inspection Template

```markdown
### Demonstrating the Raw Data Before Cleaning
Before applying any cleaning filters, imputation, or feature engineering, we must inspect the unadulterated state of the dataset to document existing artifacts, data types, missing value distributions, and potential corruption.
```

Followed by code cell:
```python
# Load and inspect uncleaned raw datasets
import pandas as pd
df_raw = pd.read_csv('../datasets/injuries_v2.csv')
print("Shape of raw dataset:", df_raw.shape)
df_raw.head(10)
```

Followed by description & info:
```markdown
### Summary Statistics and Null Value Distribution
We examine the column types and non-null counts to detect data gaps.
```

Followed by code cell:
```python
# Statistical profile and missing value audit
display(df_raw.describe())
print(df_raw.info())
print("\nMissing values per column:")
print(df_raw.isna().sum())
```

---

## 3. Graph Cell Pairs (Code Cell + Markdown Interpretation)

### Rule: Every graph must have:
1. **Pre-graph Markdown cell**: Explaining what the graph plots, why it was chosen, and what questions it answers.
2. **Graph Code Cell**: Standalone cell with under 100 lines of code, clear titles, labels, and color palettes.
3. **Post-graph Interpretation Markdown cell**: Rigorous analysis of the visualization's takeaways.

#### Example: Distribution of Days Missed
**Pre-graph markdown:**
```markdown
### Analyzing the Distribution of Injury Severities (Days Missed)
To understand the typical duration of player absences, we visualize the distribution of calendar days missed across all recorded injuries. Because absence durations span from minor knocks (1–3 days) to catastrophic ligament tears (>300 days), we use both linear and logarithmic scaling to inspect skewness and tail density.
```

**Graph code cell:**
```python
# Plot distribution of calendar days missed (clipped at 180 days for visual clarity)
import matplotlib.pyplot as plt
import seaborn as sns

plt.figure(figsize=(10, 5))
sns.histplot(df_clean['days_missed'].clip(upper=180), bins=45, kde=True, color='#2b5c8f')
plt.title('Distribution of Calendar Days Missed per Injury Spell (Clipped at 180 Days)', fontsize=13, fontweight='bold')
plt.xlabel('Days Missed', fontsize=11)
plt.ylabel('Injury Frequency', fontsize=11)
plt.axvline(df_clean['days_missed'].median(), color='#d9534f', linestyle='--', label=f"Median: {df_clean['days_missed'].median():.0f} days")
plt.legend(frameon=True)
plt.tight_layout()
plt.show()
```

**Post-graph interpretation:**
```markdown
#### Interpretation of Absence Duration Distribution
The visualization confirms a pronounced right-skewed distribution characteristic of clinical athletic data:
- **Short-Term Absences (1–14 days)**: Over 55% of all injuries fall into this category, predominantly composed of minor muscle fatigue, minor contusions, and preventative rest periods.
- **Moderate Absences (15–42 days)**: Represents grade I and grade II muscle strains and moderate ankle sprains.
- **Long-Term Traumas (>60 days)**: Forms an extended heavy tail comprising joint reconstructions (e.g., ACL tears) and bone fractures.
- **Analytical Takeaway**: Standard mean-based metrics will be heavily skewed by extreme outliers; median days missed (~11 days) and interquartile ranges provide a much more stable representation of typical player unavailability.
```

---

## 4. Unsupervised Learning Templates (PCA vs. t-SNE & Clustering)

### Pre-Clustering Silhouette Explanation:
```markdown
### Determining Optimal Clusters: The Elbow Method and Silhouette Analysis
Rather than choosing the number of clusters arbitrarily, we rigorously evaluate candidate values of $k$ ($k \in [2, 8]$) using the Within-Cluster Sum of Squares (Inertia) and the **Silhouette Coefficient**. The Silhouette score measures how similar an observation is to its own cluster compared to other clusters, providing a standardized metric between -1 and +1 to validate cluster cohesion and separation.
```

---

## 5. Supervised Learning & Explainability Templates

### Convergence Analysis Writeup:
```markdown
### Training Convergence and Overfitting Diagnostics
To ensure the deep neural network and gradient-boosted models generalize effectively, we plot the training loss versus validation loss across training iterations. Convergence is achieved when the validation loss stabilizes without diverging from the training trajectory.
```

### SHAP Interpretation Writeup:
```markdown
### Model Explainability via SHAP (SHapley Additive exPlanations)
To translate "black-box" predictions into actionable medical intelligence, we compute SHAP values based on cooperative game theory. Each feature's SHAP value represents its marginal contribution to shifting the model's prediction away from the baseline expected probability.
```
