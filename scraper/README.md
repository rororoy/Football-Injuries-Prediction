# Transfermarkt Injury Scraper

A robust, fault-tolerant Python scraper designed to extract comprehensive historical injury records from Transfermarkt.

---

## 📌 Features

* **Target Prioritization**: Queries `appearances.csv` and `players.csv` to rank players by total career appearances, scraping top-flight and heavily active players first.
* **Anti-Bot & Rate Limiting**: Employs configurable randomized delay with jitter (default: `1.5s` to `3.0s`) and exponential backoff upon encountering HTTP 429/403 responses.
* **Checkpoint & Resume**: Tracks processed player IDs in `scraper/checkpoint.json`. If stopped or interrupted, restarting the scraper immediately resumes from where it left off.
* **Streaming CSV Output**: Writes records directly to `datasets/tm/data/injuries.csv` with instant disk flush, preventing data loss in case of unexpected termination.
* **Standardized Schema**: Parses dates into ISO format (`YYYY-MM-DD`) and extracts numerical metrics (`days_missed`, `games_missed`).

---

## 🚀 Usage

### 1. Test / Pilot Run
Run a small batch (e.g. 10 players) to verify connectivity, parsing, and checkpointing:

```bash
/opt/homebrew/anaconda3/bin/python scraper/scrape_injuries.py --limit 10
```

### 2. Full Run (or Background Execution)
Run against all players with $\ge 1$ appearances in the dataset:

```bash
/opt/homebrew/anaconda3/bin/python scraper/scrape_injuries.py
```

To run in the background with output redirected to a log file:
```bash
nohup /opt/homebrew/anaconda3/bin/python scraper/scrape_injuries.py > scraper/scraper.log 2>&1 &
```

### 3. Custom Rate Limiting & Options
```bash
/opt/homebrew/anaconda3/bin/python scraper/scrape_injuries.py \
    --min-delay 2.0 \
    --max-delay 4.0 \
    --min-appearances 10 \
    --limit 500
```

---

## ⚙️ CLI Arguments

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--limit` | `int` | `None` | Max number of players to scrape in this run. |
| `--min-appearances` | `int` | `1` | Only scrape players who have at least this many appearances. |
| `--min-delay` | `float` | `1.5` | Minimum randomized delay between requests (seconds). |
| `--max-delay` | `float` | `3.0` | Maximum randomized delay between requests (seconds). |
| `--data-dir` | `str` | `datasets/tm/data` | Path to Transfermarkt CSV directory. |
| `--output-file` | `str` | `datasets/tm/data/injuries.csv` | Output file for scraped injury records. |
| `--checkpoint-file` | `str` | `scraper/checkpoint.json` | JSON checkpoint tracking processed player IDs. |
| `--reset-checkpoint` | `flag` | `False` | Reset checkpoint and start over from scratch. |

---

## 📊 Output Schema (`injuries.csv`)

| Column | Type | Example | Description |
| :--- | :--- | :--- | :--- |
| `player_id` | `int` | `28003` | Matches `player_id` in `players.csv` and `appearances.csv`. |
| `season` | `string` | `"23/24"` | Season tag on Transfermarkt. |
| `injury_reason` | `string` | `"Hamstring injury"` | Medical/clinical diagnosis or reason. |
| `from_date` | `string` | `2023-11-15` | Injury onset date (`YYYY-MM-DD`). |
| `until_date` | `string` | `2023-12-05` | Return to play date (`YYYY-MM-DD`), or empty if ongoing. |
| `days_missed` | `int` | `20` | Total calendar days missed. |
| `games_missed` | `int` | `4` | Total official matches missed. |
