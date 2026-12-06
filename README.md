# Predicting Football Injuries from Public Data

*Data Science Workshop, final project · Roy Lavrov, Yagil Markusfeld*

Football clubs predict injuries with private data: GPS vests, medical screenings and daily training loads. We asked
what a club with none of that could do:

> **Using only public Transfermarkt data, how much of a player's injury risk in the coming week can we predict?**

**Read the full report:** [`reports/FinalRender.html`](reports/FinalRender.html) is the final notebook rendered with all
its outputs (GitHub shows HTML as code, so download it and open it in a browser). You can also read the notebook
directly [on nbviewer](https://nbviewer.org/github/rororoy/Football-Injuries-Prediction/blob/main/notebooks/FinalNotebookVersion.ipynb).

## In short

This is a workshop project, not a product. We played the role of a club's medical team that only has public data.
We expected to find close to nothing. Instead we found a weak but real signal, and it held up on seasons the model
never saw:

- On the two test seasons (2024/25 and 2025/26), the final model ranks the injury weeks **2.33x better than random
  chance** (PR-AUC 0.0514, against 0.0221 for a random guess; ROC-AUC 0.71).
- The **5% of player-weeks the model rates riskiest end in a new injury 6.9% of the time. A random week does so 2.2%
  of the time, so a flagged week is about 3x as likely to bring an injury.** Those weeks hold 15.6% of all the
  injuries.
- Most flagged weeks still pass without an injury. The model could help a medical team decide whom to check
  first. It could not replace the team.

## The data

- **Matches and players:** the [Football Data from Transfermarkt](https://www.kaggle.com/datasets/davidcariboo/player-scores)
  Kaggle dataset (players, 1.9 million appearances, line-ups, competitions).
- **Injuries:** the Kaggle dataset has none, so we scraped the injury page of each of its 50,149 players from
  Transfermarkt. Our first run read only the first page of each injury table (up to 15 injuries) and skipped 20,619
  players. A second overnight run scraped those players again and followed every page.
- **Cleaning:** we dropped rows with missing values (no imputation). We grouped the injury reasons into types with
  keyword rules and removed illnesses and rest days. We merged overlapping entries of the same absence and removed
  impossible heights and duplicate appearances. Every step is logged. 133,467 injuries remain.

## The task

Each row is a **player-week**: one player on one Monday of the season (August to May), over 14 seasons
(2012/13 to 2025/26). A player is included if he played in the last 60 days and is not already injured. The label
is whether **a new injury starts that week** (Monday to Sunday). Every feature uses only what was known before that
Monday.

That gives **2,781,850 player-weeks of 28,130 players, and only 1.94% of them have a new injury.**

The final model uses 25 features:

| Group | Features |
|---|---|
| Workload | minutes in the last 15, 30 and 45 days; matches, starts and unused-sub appearances (30 days); games on 3 days of rest or less; European games; cards (90 days); a sudden jump in load (acute:chronic ratio); days since the last match |
| Injury history | injuries in the career and in the last year; days missed in the last 15, 30 and 45 days; days since returning from the last injury |
| Profile | age, height, position, plays in a Big-5 league |
| Club | injuries per player the club recorded last season (how fully the club reports) |

## Metrics for a 2% problem

Only about 2 weeks in 100 have an injury. A model that always says "no injury" is 98% accurate and useless, so
accuracy tells us nothing here. We used:

- **PR-AUC (average precision)** as the main score. It measures how well the injury weeks are ranked at the top.
  A random guess scores the injury rate (about 0.02), so we also report the **lift**: PR-AUC divided by the injury
  rate, which is how many times better than chance the model is.
- **ROC-AUC** as a second ranking score (0.5 is a coin flip). It does not depend on the injury rate, so it can
  compare groups with different rates.
- **The Brier score**, to check that the predicted probabilities are honest, against always predicting the
  average rate.
- **95% confidence intervals** from a bootstrap that resamples whole players, because the weeks of one player are
  linked. We counted a change as an improvement only when the interval of the gain was above zero.
- **A split by time, never at random:** training on 2014/15 to 2021/22, validation on 2022/23 and 2023/24, and
  test on 2024/25 and 2025/26. Every choice was made on the validation seasons, and the test seasons were used
  once, at the end.

## Results

### The leading models (validation seasons, final features)

| Model | PR-AUC | 95% interval | ROC-AUC | Brier |
|---|---|---|---|---|
| Random guess (the injury rate) | 0.0217 | | 0.500 | 0.0212 |
| Logistic regression | 0.0471 | 0.0451 – 0.0494 | 0.685 | 0.0210 |
| Neural network (PyTorch) | 0.0483 | 0.0464 – 0.0506 | 0.688 | 0.0209 |
| HistGradientBoosting | 0.0509 | 0.0484 – 0.0537 | 0.699 | 0.0209 |
| **XGBoost (tuned)** | **0.0526** | **0.0500 – 0.0556** | **0.700** | **0.0209** |

The boosted trees lead, but the intervals overlap: even logistic regression finds most of the signal. In our first
attempt (15 features, four seasons of training), logistic regression, a random forest, HistGradientBoosting and an
sklearn MLP scored PR-AUC 0.040 to 0.046, a lift of 1.9x to 2.1x.

### The final test (2024/25 and 2025/26, used once)

| Model | PR-AUC | 95% interval | Lift over chance | ROC-AUC | Brier |
|---|---|---|---|---|---|
| Random guess (the injury rate) | 0.0221 | | 1.00x | 0.500 | 0.0216 |
| First attempt: HistGradientBoosting | 0.0465 | 0.0443 – 0.0484 | 2.10x | 0.690 | 0.0214 |
| **Final: XGBoost** | **0.0514** | **0.0495 – 0.0533** | **2.33x** | **0.710** | **0.0213** |

The final model beats the first attempt on the unseen seasons (95% interval of the gain: 0.0035 to 0.0064). The
Brier score improves only a little over the naive guess, which is normal for an event this rare.

### What we tried

We changed one thing at a time and judged it on the validation seasons:

| Step | What changed | Result |
|---|---|---|
| Training seasons | left out the two COVID seasons; trained on 6 and 8 seasons instead of 4 | COVID seasons don't hurt; 8 seasons are a little better (0.0464 → 0.0474). Kept 8 |
| New features | added 9 features on how the player was used: starts, bench, short rest, European games, cards, load jumps, days since the last match and the last comeback | the clearest gain (0.0474 → 0.0502, interval of the gain 0.0015 to 0.0042). Kept |
| Reporting bias | added the club's recorded injuries per player last season | small gain (0.0502 → 0.0509), interval includes zero. Kept |
| Separate models | one model for the Big-5 and one for the other leagues | worse than one model for all leagues in both groups. Dropped |
| Stronger models | tuned XGBoost (tree depth and learning rate, early stopping) and a PyTorch network | XGBoost is the best model (0.0526). Kept |
| Longer horizons | an injury in the next 14 or 28 days instead of 7 | higher PR-AUC only because there are more injuries; the lift falls (2.43x → 2.24x → 2.10x). Kept 7 days |

### What the model sees and what it misses

- **Fatigue injuries are the most visible:** muscle injuries score ROC-AUC 0.735, against 0.689 for knocks and
  broken bones from contact. The two intervals don't overlap.
- **First injuries are the hardest (0.631):** without an injury history the model has only workload and profile.
- **The most important features (SHAP):** starts in the last 30 days, career injuries, the club's recording,
  days since the last match, days since the last comeback, minutes in the last 30 days and injuries in the last
  year.

### Reporting bias

Transfermarkt does not record every injury in every league. The share of weeks with a recorded injury grows from
1.25% in 2012/13 to about 2% from 2016/17 on. We clustered the clubs (K-Means on injuries per player, the share of
short injuries and the median injury length; k = 3, chosen by silhouette 0.43) and found three recording styles:
*detailed* clubs (1.16 injuries per player per season), *sparse* clubs (0.41) and *almost empty* clubs (0.11).
Clubs in Germany, Italy and Türkiye are almost always detailed, while those in Denmark, Ukraine, Portugal and Russia
are mostly sparse. This finding became the club feature above.

## Methods at a glance

- **Exploration:** injury rate by season, workload, age and position, and the correlations between the features.
- **Unsupervised learning:** PCA against t-SNE on the player-weeks and on the club-seasons, and K-Means with the
  elbow method and silhouette scores.
- **Supervised learning:** logistic regression, random forest, HistGradientBoosting and an sklearn MLP, then a
  tuned XGBoost and a PyTorch network with its own training loop (binary cross-entropy, dropout, early stopping).
- **Checks:** loss curves for convergence and overfitting, SHAP for explainability, and an error analysis of the
  injuries the model catches and misses.

## Limitations

- The label means "Transfermarkt recorded an injury", not "an injury happened". Recording differs by club, league
  and season.
- Injury types come from simple keyword rules. About 40% of the injuries (for example "knee injury" or "unknown
  injury") get no type.
- Public data has no training load and no medical data, which limits how far the signal can go.

## The repository

| Path | What it is |
|---|---|
| `notebooks/FinalNotebookVersion.ipynb` | The final notebook |
| `reports/FinalRender.html` | The final notebook rendered with all its outputs |
| `notebooks/figures/` | The diagram of the neural network |
| `notebooks/archive/` | The project proposal and earlier drafts |
| `Data/injuries_v2.csv` | Every scraped injury, from both rounds (used by the final notebook) |
| `Data/players_with_injuries.csv` | Players joined with their injuries, from an early analysis |
| `datasets/` | Earlier copies of the Kaggle tables and the first-round injuries, used by the drafts |
| `scraper/` | The first scraping round, with its own README |
| `src/scrape_injuries.py` | The second scraping round: scrapes the missed players again and follows every page |
| `requirements.txt` | The Python packages |

## How to run

1. The CSV files are stored with Git LFS. Run `git lfs install` before cloning, or `git lfs pull` after.
2. Download the [Kaggle dataset](https://www.kaggle.com/datasets/davidcariboo/player-scores) (about 900 MB, so it
   isn't stored here) and unzip its CSV files into `Data/Football Data from Transfermarket/`. The notebook reads
   `players.csv`, `appearances.csv`, `competitions.csv` and `game_lineups.csv` from there.
3. Install the packages:
   ```bash
   pip install -r requirements.txt
   ```
   On a Mac, XGBoost also needs OpenMP: `brew install libomp`.
4. Open `notebooks/FinalNotebookVersion.ipynb` and run all the cells. A full run takes about 6 to 7 minutes on a
   laptop. Always run the setup cell first: it imports XGBoost before PyTorch and keeps PyTorch on one core,
   otherwise the two can freeze each other on a Mac.

## References

1. Football Data from Transfermarkt (Kaggle dataset): https://www.kaggle.com/datasets/davidcariboo/player-scores
2. Transfermarkt player injury pages: https://www.transfermarkt.co.uk
