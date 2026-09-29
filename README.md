# Predicting Football Injuries from Public Data

We combine the [Football Data from Transfermarkt](https://www.kaggle.com/datasets/davidcariboo/player-scores)
Kaggle dataset with injury histories we scraped from Transfermarkt, and ask whether public match data can
show an injury coming.

## What's in the repo

| Path | What it is |
|---|---|
| `notebooks/ProjectSkeleton.ipynb` | The main project notebook |
| `notebooks/ProjectSkeleton.html` | The same notebook exported to HTML with all its outputs, for reading without Jupyter |
| `notebooks/injury_prediction_proposal.ipynb`<br>`notebooks/test_clean.ipynb`<br>`notebooks/injury_risk_and_invisible_injuries.ipynb` | Proposal and analysis notebooks (they read `datasets/`) |
| `Data/injuries_v2.csv` | Every scraped injury, from both scraping rounds |
| `Data/players_with_injuries.csv` | Players joined with their injuries, classified by body site, tissue and contact |
| `datasets/` | Data used by the proposal and analysis notebooks |
| `scraper/` | First scraping round |
| `src/scrape_injuries.py` | Second scraping round: re-scrapes the players the first round missed |

## Running the main notebook

1. CSV files are stored with Git LFS. Run `git lfs install` before cloning, or `git lfs pull` after.
2. Download the [Kaggle dataset](https://www.kaggle.com/datasets/davidcariboo/player-scores) and unzip its
   CSV files into `Data/Football Data from Transfermarket/`. It is about 900 MB, so it isn't stored here.
3. Install the packages: `pip install numpy pandas matplotlib seaborn shap scikit-learn xgboost torch plotly`.
   On a Mac, XGBoost also needs OpenMP: `brew install libomp`.
4. Open `notebooks/ProjectSkeleton.ipynb` and run it from the top (about two minutes). Always run the setup cell
   first: it imports XGBoost before PyTorch and keeps PyTorch on one core, otherwise the two can freeze each
   other on a Mac.
5. To refresh the HTML version: `jupyter nbconvert --to html notebooks/ProjectSkeleton.ipynb`.
