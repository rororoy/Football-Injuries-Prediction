#!/usr/bin/env python3
"""
Transfermarkt Injury Scraper
============================
Automated, rate-limited, fault-tolerant scraper to collect historical player injury
records from Transfermarkt.

Features:
- Prioritizes players by total appearances (descending order).
- Randomized delay with jitter and exponential backoff on 429/403 rate limits.
- Checkpoint / Resume mechanism (scraper/checkpoint.json).
- Streaming CSV writer appending directly to datasets/tm/data/injuries.csv.
- Robust date and integer parsing handling missing or ongoing absences.
"""

import os
import sys
import time
import json
import random
import re
import argparse
import logging
from datetime import datetime, timezone
from typing import List, Dict, Optional, Set, Tuple
import urllib.request
import urllib.error
import pandas as pd
from bs4 import BeautifulSoup

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("injury_scraper")

DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datasets", "tm", "data")
DEFAULT_OUTPUT_CSV = os.path.join(DEFAULT_DATA_DIR, "injuries.csv")
DEFAULT_CHECKPOINT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint.json")

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]


class CheckpointManager:
    """Manages processed player IDs and scraping stats for seamless resume."""

    def __init__(self, checkpoint_path: str):
        self.checkpoint_path = checkpoint_path
        self.processed_player_ids: Set[int] = set()
        self.stats = {
            "total_processed": 0,
            "total_injuries_found": 0,
            "total_errors": 0,
            "last_updated": None,
        }
        self.load()

    def load(self):
        if os.path.exists(self.checkpoint_path):
            try:
                with open(self.checkpoint_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.processed_player_ids = set(data.get("processed_player_ids", []))
                self.stats = data.get("stats", self.stats)
                logger.info(f"Loaded checkpoint with {len(self.processed_player_ids)} already processed players.")
            except Exception as e:
                logger.warning(f"Failed to load checkpoint file ({e}), starting fresh.")

    def save(self):
        temp_path = self.checkpoint_path + ".tmp"
        self.stats["last_updated"] = datetime.now(timezone.utc).isoformat()
        payload = {
            "processed_player_ids": sorted(list(self.processed_player_ids)),
            "stats": self.stats,
        }
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        os.replace(temp_path, self.checkpoint_path)

    def mark_processed(self, player_id: int, injury_count: int, is_error: bool = False):
        self.processed_player_ids.add(player_id)
        self.stats["total_processed"] += 1
        self.stats["total_injuries_found"] += injury_count
        if is_error:
            self.stats["total_errors"] += 1
        self.save()

    def is_processed(self, player_id: int) -> bool:
        return player_id in self.processed_player_ids


class CSVStreamWriter:
    """Incrementally writes injury records to CSV with automatic header creation."""

    CSV_COLUMNS = [
        "player_id",
        "season",
        "injury_reason",
        "from_date",
        "until_date",
        "days_missed",
        "games_missed",
    ]

    def __init__(self, output_path: str):
        self.output_path = output_path
        self._ensure_header()

    def _ensure_header(self):
        if not os.path.exists(self.output_path) or os.path.getsize(self.output_path) == 0:
            os.makedirs(os.path.dirname(os.path.abspath(self.output_path)), exist_ok=True)
            with open(self.output_path, "w", encoding="utf-8") as f:
                f.write(",".join(self.CSV_COLUMNS) + "\n")

    def append_rows(self, rows: List[Dict]):
        if not rows:
            return
        with open(self.output_path, "a", encoding="utf-8") as f:
            for row in rows:
                line = [
                    str(row.get("player_id", "")),
                    f'"{str(row.get("season", "")).replace(chr(34), chr(39))}"',
                    f'"{str(row.get("injury_reason", "")).replace(chr(34), chr(39))}"',
                    str(row.get("from_date", "")),
                    str(row.get("until_date", "")),
                    str(row.get("days_missed", "")),
                    str(row.get("games_missed", "")),
                ]
                f.write(",".join(line) + "\n")
            f.flush()


def parse_date(date_str: str) -> Optional[str]:
    """Parse various date strings into standard YYYY-MM-DD format."""
    if not date_str:
        return None
    date_str = date_str.strip()
    if not date_str or date_str in ["?", "-", "N/A", "Unknown", "Season end"]:
        return None

    # Supported date formats on Transfermarkt (UK, US, German, etc.)
    formats = [
        "%d/%m/%Y",  # 18/09/2017
        "%b %d, %Y",  # Sep 18, 2017
        "%B %d, %Y",  # September 18, 2017
        "%d.%m.%Y",  # 18.09.2017
        "%Y-%m-%d",  # 2017-09-18
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


def parse_number(text: str) -> Optional[int]:
    """Extract integer number from strings like '13 days', '2', etc."""
    if not text:
        return None
    clean = re.sub(r"[^\d]", "", str(text).strip())
    if clean.isdigit():
        return int(clean)
    return None


def parse_injury_page(html: str, player_id: int) -> List[Dict]:
    """Parses HTML content from a Transfermarkt injury page and extracts structured records."""
    injuries = []
    soup = BeautifulSoup(html, "html.parser")

    # Locate the main injury table (responsive-table)
    table = soup.find("div", class_="responsive-table")
    if not table:
        # Fallback to any table with class items
        table = soup.find("table", class_="items")

    if not table:
        return injuries

    rows = table.find_all("tr", class_=["odd", "even"])
    for row in rows:
        tds = row.find_all("td")
        # Standard columns: [Season, Injury Reason, From, Until, Days, Games missed]
        if len(tds) < 5:
            continue

        season = tds[0].get_text(strip=True)
        injury_reason = tds[1].get_text(strip=True)
        from_raw = tds[2].get_text(strip=True)
        until_raw = tds[3].get_text(strip=True)
        days_raw = tds[4].get_text(strip=True)
        games_raw = tds[5].get_text(strip=True) if len(tds) > 5 else ""

        from_date = parse_date(from_raw)
        until_date = parse_date(until_raw)
        days_missed = parse_number(days_raw)
        games_missed = parse_number(games_raw)

        # Basic sanity checks
        if not injury_reason or injury_reason == "-":
            continue

        injuries.append(
            {
                "player_id": player_id,
                "season": season,
                "injury_reason": injury_reason,
                "from_date": from_date or "",
                "until_date": until_date or "",
                "days_missed": days_missed if days_missed is not None else "",
                "games_missed": games_missed if games_missed is not None else "",
            }
        )

    return injuries


def fetch_url(url: str, max_retries: int = 100, backoff_factor: float = 2.0) -> Optional[str]:
    """Fetches URL with rotating User-Agents and exponential backoff on rate limits."""
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.transfermarkt.com/",
        "Connection": "keep-alive",
    }

    req = urllib.request.Request(url, headers=headers)
    wait_time = 15.0

    for attempt in range(1, max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                if response.status == 200:
                    return response.read().decode("utf-8", errors="replace")
                logger.warning(f"Unexpected status code {response.status} for URL: {url}")
        except urllib.error.HTTPError as e:
            if e.code in [429, 403]:
                logger.warning(
                    f"Rate limited or forbidden (HTTP {e.code}) on attempt {attempt}/{max_retries}. Backing off for {wait_time:.1f}s..."
                )
                time.sleep(wait_time)
                wait_time *= backoff_factor
                headers["User-Agent"] = random.choice(USER_AGENTS)
                req = urllib.request.Request(url, headers=headers)
            elif e.code == 404:
                logger.info(f"Page not found (HTTP 404) for URL: {url}")
                return None
            else:
                logger.warning(f"HTTP error {e.code} on attempt {attempt}: {e}")
                time.sleep(3.0)
        except Exception as e:
            logger.warning(f"Network error on attempt {attempt}/{max_retries} for {url}: {e}")
            time.sleep(3.0)

    logger.error(f"Failed to fetch {url} after {max_retries} attempts.")
    return None


def get_target_players(data_dir: str, min_appearances: int = 1) -> pd.DataFrame:
    """Loads and aggregates players from appearances.csv and players.csv, sorted by appearances descending."""
    players_csv = os.path.join(data_dir, "players.csv")
    appearances_csv = os.path.join(data_dir, "appearances.csv")

    if not os.path.exists(players_csv):
        raise FileNotFoundError(f"Missing players file: {players_csv}")
    if not os.path.exists(appearances_csv):
        raise FileNotFoundError(f"Missing appearances file: {appearances_csv}")

    logger.info("Loading players and appearances to determine target cohort...")
    players_df = pd.read_csv(players_csv, usecols=["player_id", "name", "url", "last_season", "sub_position"])
    
    # Aggregate appearance counts
    app_counts = pd.read_csv(appearances_csv, usecols=["player_id"])["player_id"].value_counts().reset_index()
    app_counts.columns = ["player_id", "appearances_count"]

    # Merge and filter
    merged = pd.merge(players_df, app_counts, on="player_id", how="inner")
    filtered = merged[merged["appearances_count"] >= min_appearances].copy()
    
    # Sort descending by appearances
    filtered = filtered.sort_values(by="appearances_count", ascending=False).reset_index(drop=True)
    logger.info(f"Found {len(filtered)} target players with >= {min_appearances} appearances.")
    return filtered


def get_injury_url(profile_url: str) -> str:
    """Converts a Transfermarkt profile URL to its corresponding injury history URL."""
    url = profile_url.replace("/profil/", "/verletzungen/")
    # Ensure domain is transfermarkt.com
    url = re.sub(r"https?://www\.transfermarkt\.[a-z\.]+", "https://www.transfermarkt.com", url)
    return url


def run_scraper(args):
    """Main execution loop for the injury scraper."""
    os.makedirs(os.path.dirname(os.path.abspath(args.checkpoint_file)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.output_file)), exist_ok=True)

    if args.reset_checkpoint and os.path.exists(args.checkpoint_file):
        logger.warning(f"Resetting checkpoint file: {args.checkpoint_file}")
        os.remove(args.checkpoint_file)

    checkpoint = CheckpointManager(args.checkpoint_file)
    writer = CSVStreamWriter(args.output_file)

    target_df = get_target_players(args.data_dir, min_appearances=args.min_appearances)
    
    # Filter out already processed
    unprocessed_df = target_df[~target_df["player_id"].isin(checkpoint.processed_player_ids)].copy()
    
    if args.limit:
        unprocessed_df = unprocessed_df.head(args.limit)

    total_to_process = len(unprocessed_df)
    logger.info(f"Starting scrape for {total_to_process} players (min delay: {args.min_delay}s, max delay: {args.max_delay}s)...")
    logger.info(f"Output destination: {args.output_file}")

    start_time = time.time()
    for idx, (_, row) in enumerate(unprocessed_df.iterrows(), start=1):
        player_id = int(row["player_id"])
        player_name = row["name"]
        profile_url = str(row["url"])
        app_count = row["appearances_count"]

        injury_url = get_injury_url(profile_url)
        
        # Polite randomized sleep before request
        delay = random.uniform(args.min_delay, args.max_delay)
        time.sleep(delay)

        html = fetch_url(injury_url)
        if html is None:
            checkpoint.mark_processed(player_id, injury_count=0, is_error=True)
            logger.warning(f"[{idx}/{total_to_process}] Player {player_id} ({player_name}, {app_count} apps) - Fetch failed.")
            continue

        injuries = parse_injury_page(html, player_id)
        writer.append_rows(injuries)
        checkpoint.mark_processed(player_id, injury_count=len(injuries))

        elapsed = time.time() - start_time
        rate = idx / (elapsed / 60.0) if elapsed > 0 else 0
        logger.info(
            f"[{idx}/{total_to_process}] Player {player_id} ({player_name}, {app_count} apps) "
            f"-> Found {len(injuries)} injuries | Speed: {rate:.1f} players/min"
        )

    total_elapsed = time.time() - start_time
    logger.info("=" * 60)
    logger.info(f"Scraping run completed in {total_elapsed / 60.0:.2f} minutes.")
    logger.info(f"Total processed in this session: {total_to_process}")
    logger.info(f"Cumulative stats in checkpoint: {checkpoint.stats}")
    logger.info("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Transfermarkt Player Injury Scraper")
    parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR, help="Path to datasets/tm/data")
    parser.add_argument("--output-file", default=DEFAULT_OUTPUT_CSV, help="Path to output injuries.csv")
    parser.add_argument("--checkpoint-file", default=DEFAULT_CHECKPOINT_FILE, help="Path to checkpoint.json")
    parser.add_argument("--min-delay", type=float, default=1.5, help="Minimum delay between requests (seconds)")
    parser.add_argument("--max-delay", type=float, default=3.0, help="Maximum delay between requests (seconds)")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of players to scrape")
    parser.add_argument("--min-appearances", type=int, default=1, help="Minimum appearances threshold")
    parser.add_argument("--reset-checkpoint", action="store_true", help="Reset checkpoint and start from scratch")

    args = parser.parse_args()
    run_scraper(args)


if __name__ == "__main__":
    main()
