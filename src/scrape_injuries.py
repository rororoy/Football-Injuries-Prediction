"""
Fill the two holes the audit found in injuries.csv.

    20,619  players never requested at all (the original crawl universe was
            appearances.csv, so these carry no rows for a reason that has
            nothing to do with their health)
     1,860  players whose history was cut off at Transfermarkt's 15-row page
            limit, because only page one was fetched

Both are re-scraped here. The single most important thing this script does is
record a player who was checked and had NO injuries as a *fact*
(`status='done', n_injuries=0`) rather than as an absent row. That distinction
is what the original scrape lost, and it is what made 20,619 players look
healthy when they had simply never been asked about.

CRASH SAFETY
    All state lives in one SQLite file (data/scrape/injuries_scrape.db) in WAL
    mode with synchronous=FULL. Each player is written in a single transaction
    -- injuries and status together -- and committed before the next request.
    Kill the process, close the laptop, lose power: you lose at most the one
    player in flight. Re-running picks up exactly where it stopped.

    Re-scraping a player is idempotent: his old rows are deleted inside the
    same transaction that writes the new ones.

USAGE
    python src/scrape_injuries.py selftest        # verify the parser first
    python src/scrape_injuries.py init            # build the work queue
    python src/scrape_injuries.py run             # scrape; safe to Ctrl-C
    python src/scrape_injuries.py run --delay 3   # be gentler
    python src/scrape_injuries.py status          # progress + ETA
    python src/scrape_injuries.py retry           # requeue failed players
    python src/scrape_injuries.py export          # write the merged CSVs

Roughly 22,500 players at ~1.2 pages each and a 2s delay is a 15-hour run.
It is designed to be left overnight and resumed the next evening.
"""
from __future__ import annotations

import argparse
import random
import re
import signal
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "Data" / "scrape" / "injuries_scrape.db"
TM = ROOT / "Data" / "Football Data from Transfermarket"

BASE = "https://www.transfermarkt.co.uk"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9",
}

MAX_ATTEMPTS = 4            # per player, across runs
MAX_PAGES = 20             # a hard stop; nobody has 300 logged injuries
REQUEST_TIMEOUT = 30.0
BACKOFF_STEPS = [5, 20, 60, 180]      # transport errors / 5xx
THROTTLE_BACKOFF = [60, 180, 600, 1800]   # 429 / 403 -- the site asking us to stop

_stop = False


def _on_signal(signum, _frame):
    """Finish the player in flight, commit, then exit. Never leave a half-write."""
    global _stop
    if _stop:
        print("\n  second signal - exiting immediately", flush=True)
        sys.exit(130)
    _stop = True
    print(f"\n  signal {signum} received - finishing current player, then stopping ...",
          flush=True)


# ---------------------------------------------------------------- storage
def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")      # survives a process kill
    con.execute("PRAGMA synchronous=FULL")      # survives a power cut
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS targets(
            player_id   INTEGER PRIMARY KEY,
            player_code TEXT,
            reason      TEXT NOT NULL,      -- never_scraped | truncated
            status      TEXT NOT NULL,      -- pending | done | failed | gone
            attempts    INTEGER NOT NULL DEFAULT 0,
            n_pages     INTEGER,
            n_injuries  INTEGER,            -- 0 is a RECORDED result, not a gap
            last_error  TEXT,
            fetched_at  TEXT
        );
        CREATE INDEX IF NOT EXISTS ix_targets_status ON targets(status);
        CREATE TABLE IF NOT EXISTS injuries(
            player_id     INTEGER NOT NULL,
            season        TEXT,
            injury_reason TEXT,
            from_date     TEXT,
            until_date    TEXT,
            days_missed   INTEGER,
            games_missed  INTEGER,
            page          INTEGER,
            row_index     INTEGER
        );
        CREATE INDEX IF NOT EXISTS ix_inj_player ON injuries(player_id);
        CREATE TABLE IF NOT EXISTS runs(
            started_at TEXT, ended_at TEXT, done INTEGER, failed INTEGER
        );
    """)
    return con


# ---------------------------------------------------------------- parsing
_DATE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_PAGE = re.compile(r"/page/(\d+)")


def _iso(txt: str) -> str | None:
    """DD/MM/YYYY -> YYYY-MM-DD. Anything else (including '-') is None."""
    m = _DATE.match(txt.strip())
    if not m:
        return None
    d, mo, y = m.groups()
    return f"{y}-{mo}-{d}"


def _int(txt: str) -> int | None:
    """'11 days' -> 11 ; '-' -> None. Transfermarkt prints a dash for zero."""
    m = re.search(r"-?\d+", txt.replace(".", "").replace(",", ""))
    return int(m.group(0)) if m else None


def parse_page(html: str, page: int) -> tuple[list[dict], int]:
    """Return (rows, max_page_seen). An absent table means zero injuries."""
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table.items")

    max_page = page
    for a in soup.select("a[href]"):
        m = _PAGE.search(a["href"])
        if m and "verletzungen" in a["href"]:
            max_page = max(max_page, int(m.group(1)))

    if table is None:
        return [], max_page

    rows: list[dict] = []
    for i, tr in enumerate(table.select("tr")):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(cells) < 6:
            continue
        season, reason, frm, until, days, games = cells[:6]
        if season.lower() == "season":          # header row
            continue
        rows.append({
            "season": season.strip(),
            "injury_reason": reason.strip(),
            "from_date": _iso(frm),
            "until_date": _iso(until),
            "days_missed": _int(days),
            "games_missed": _int(games),
            "page": page,
            "row_index": i,
        })
    return rows, max_page


def injury_url(player_id: int, code: str | None, page: int = 1) -> str:
    slug = code or "player"
    tail = "" if page == 1 else f"/page/{page}"
    return f"{BASE}/{slug}/verletzungen/spieler/{player_id}{tail}"


# ---------------------------------------------------------------- fetching
class Fetcher:
    def __init__(self, delay: float):
        self.delay = delay
        self.client = httpx.Client(headers=HEADERS, timeout=REQUEST_TIMEOUT,
                                   follow_redirects=True)
        self.throttle_hits = 0

    def close(self):
        self.client.close()

    def _sleep(self):
        # jitter so the request pattern is not a metronome
        time.sleep(self.delay * random.uniform(0.75, 1.35))

    def get(self, url: str) -> str:
        """Fetch with backoff. Raises on permanent failure; returns HTML on success."""
        last = None
        for attempt in range(len(BACKOFF_STEPS) + 1):
            if _stop:
                raise KeyboardInterrupt
            try:
                r = self.client.get(url)
                if r.status_code == 200:
                    self.throttle_hits = 0
                    self._sleep()
                    return r.text
                if r.status_code == 404:
                    raise FileNotFoundError(url)          # player page is gone
                if r.status_code in (429, 403, 503):
                    wait = THROTTLE_BACKOFF[min(self.throttle_hits,
                                                len(THROTTLE_BACKOFF) - 1)]
                    self.throttle_hits += 1
                    print(f"    HTTP {r.status_code} - backing off {wait}s "
                          f"(throttle hit #{self.throttle_hits})", flush=True)
                    self._interruptible_sleep(wait)
                    last = f"HTTP {r.status_code}"
                    continue
                last = f"HTTP {r.status_code}"
            except FileNotFoundError:
                raise
            except (httpx.TransportError, httpx.HTTPError) as e:
                last = f"{type(e).__name__}: {e}"
            if attempt < len(BACKOFF_STEPS):
                self._interruptible_sleep(BACKOFF_STEPS[attempt])
        raise RuntimeError(last or "unknown fetch failure")

    @staticmethod
    def _interruptible_sleep(seconds: float):
        end = time.time() + seconds
        while time.time() < end:
            if _stop:
                raise KeyboardInterrupt
            time.sleep(min(1.0, end - time.time()))

    def player(self, player_id: int, code: str | None) -> tuple[list[dict], int]:
        """All injury rows for one player, following pagination."""
        rows, max_page = parse_page(self.get(injury_url(player_id, code, 1)), 1)
        page = 2
        while page <= min(max_page, MAX_PAGES):
            more, seen = parse_page(self.get(injury_url(player_id, code, page)), page)
            rows.extend(more)
            max_page = max(max_page, seen)
            if not more:
                break
            page += 1
        return rows, min(max_page, MAX_PAGES)


# ---------------------------------------------------------------- commands
def cmd_init(args):
    import pandas as pd
    con = connect()
    players = pd.read_csv(TM / "players.csv", usecols=["player_id", "player_code"])
    app = pd.read_csv(TM / "appearances.csv", usecols=["player_id"])
    inj = pd.read_csv(ROOT / "Data" / "injuries.csv", usecols=["player_id"])

    scraped = set(app.player_id.unique())
    never = players[~players.player_id.isin(scraped)]
    n_spells = inj.groupby("player_id").size()
    truncated = set(n_spells[n_spells == 15].index)
    trunc = players[players.player_id.isin(truncated)]

    rows = ([(int(r.player_id), r.player_code, "never_scraped", "pending")
             for r in never.itertuples()] +
            [(int(r.player_id), r.player_code, "truncated", "pending")
             for r in trunc.itertuples()])
    with con:
        con.executemany(
            "INSERT OR IGNORE INTO targets(player_id,player_code,reason,status) "
            "VALUES(?,?,?,?)", rows)
    tot = con.execute("SELECT COUNT(*) FROM targets").fetchone()[0]
    print(f"queued {len(never):,} never-scraped + {len(trunc):,} truncated")
    print(f"targets table now holds {tot:,} players")
    print("\nnext:  python src/scrape_injuries.py run")


def cmd_run(args):
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)
    con = connect()

    q = ("SELECT player_id, player_code FROM targets "
         "WHERE status IN ('pending','failed') AND attempts < ? "
         "ORDER BY reason DESC, player_id")
    todo = con.execute(q, (MAX_ATTEMPTS,)).fetchall()
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print("nothing to do - every target is done, gone, or out of attempts.")
        print("   'status' shows the breakdown; 'retry' resets exhausted ones.")
        return

    print(f"{len(todo):,} players to fetch   delay={args.delay}s   db={DB_PATH}")
    print("Ctrl-C once to stop cleanly after the current player.\n")
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fetch = Fetcher(args.delay)
    done = failed = found = zero = 0
    t0 = time.time()

    try:
        for i, (pid, code) in enumerate(todo, 1):
            if _stop:
                break
            try:
                rows, pages = fetch.player(pid, code)
            except KeyboardInterrupt:
                break
            except FileNotFoundError:
                with con:
                    con.execute("UPDATE targets SET status='gone', attempts=attempts+1,"
                                " last_error='404', fetched_at=? WHERE player_id=?",
                                (datetime.now(timezone.utc).isoformat(), pid))
                failed += 1
                continue
            except Exception as e:                                  # noqa: BLE001
                with con:
                    con.execute("UPDATE targets SET status='failed', attempts=attempts+1,"
                                " last_error=? WHERE player_id=?", (str(e)[:300], pid))
                failed += 1
                print(f"  ! {pid}: {str(e)[:110]}", flush=True)
                continue

            # ---- one atomic transaction per player -----------------------
            with con:
                con.execute("DELETE FROM injuries WHERE player_id=?", (pid,))
                if rows:
                    con.executemany(
                        "INSERT INTO injuries(player_id,season,injury_reason,from_date,"
                        "until_date,days_missed,games_missed,page,row_index) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        [(pid, r["season"], r["injury_reason"], r["from_date"],
                          r["until_date"], r["days_missed"], r["games_missed"],
                          r["page"], r["row_index"]) for r in rows])
                con.execute(
                    "UPDATE targets SET status='done', attempts=attempts+1, n_pages=?,"
                    " n_injuries=?, last_error=NULL, fetched_at=? WHERE player_id=?",
                    (pages, len(rows), datetime.now(timezone.utc).isoformat(), pid))

            done += 1
            found += len(rows)
            zero += (len(rows) == 0)
            if i % 25 == 0 or i == len(todo):
                el = time.time() - t0
                rate = done / el if el else 0
                left = (len(todo) - i) / rate if rate else 0
                print(f"  {i:>6,}/{len(todo):,}  done={done:,} failed={failed:,}  "
                      f"rows={found:,}  zero-injury={zero:,}  "
                      f"{rate*3600:,.0f}/h  eta {left/3600:,.1f}h", flush=True)
    finally:
        fetch.close()
        with con:
            con.execute("INSERT INTO runs(started_at,ended_at,done,failed) VALUES(?,?,?,?)",
                        (started, datetime.now(timezone.utc).isoformat(), done, failed))
        print(f"\nstopped cleanly. {done:,} players written, {failed:,} failed, "
              f"{found:,} injury rows, {zero:,} confirmed injury-free.")
        print("re-run the same command to continue where this left off.")


def cmd_status(args):
    con = connect()
    print(f"db: {DB_PATH}\n")
    print("targets by status:")
    for st, n in con.execute("SELECT status, COUNT(*) FROM targets GROUP BY status"
                             " ORDER BY 2 DESC"):
        print(f"  {st:<10}{n:>8,}")
    tot, done = con.execute(
        "SELECT COUNT(*), SUM(status='done') FROM targets").fetchone()
    done = done or 0
    print(f"\nprogress: {done:,}/{tot:,}  ({100*done/tot if tot else 0:.1f}%)")
    r = con.execute("SELECT COUNT(*), COUNT(DISTINCT player_id) FROM injuries").fetchone()
    print(f"injury rows collected: {r[0]:,} across {r[1]:,} players")
    z = con.execute("SELECT COUNT(*) FROM targets WHERE status='done'"
                    " AND n_injuries=0").fetchone()[0]
    print(f"confirmed injury-free (a real answer, not a gap): {z:,}")
    mp = con.execute("SELECT COUNT(*) FROM targets WHERE n_pages>1").fetchone()[0]
    print(f"players needing more than one page: {mp:,}")
    for st, n, e in con.execute(
            "SELECT status, COUNT(*), last_error FROM targets WHERE last_error"
            " IS NOT NULL GROUP BY last_error ORDER BY 2 DESC LIMIT 5"):
        print(f"  error x{n:<6} {str(e)[:90]}")


def cmd_retry(args):
    con = connect()
    with con:
        n = con.execute("UPDATE targets SET attempts=0, status='pending' "
                        "WHERE status='failed'").rowcount
    print(f"requeued {n:,} failed players. Run 'run' again.")


def cmd_export(args):
    import pandas as pd
    con = connect()
    new = pd.read_sql_query(
        "SELECT player_id,season,injury_reason,from_date,until_date,days_missed,"
        "games_missed FROM injuries", con)
    old = pd.read_csv(ROOT / "Data" / "injuries.csv")

    rescraped = set(pd.read_sql_query(
        "SELECT player_id FROM targets WHERE status='done'", con).player_id)
    # For a re-scraped player the new pull is complete; the old rows were capped.
    old_keep = old[~old.player_id.isin(rescraped)].copy()
    old_keep["scrape_source"] = "original"
    new["scrape_source"] = "rescrape"
    merged = pd.concat([old_keep, new], ignore_index=True)
    merged["season"] = merged.season.astype(str).str.strip('"')
    out = ROOT / "Data" / "injuries_v2.csv"
    merged.to_csv(out, index=False)

    # The coverage table is the actual fix: it says who was ASKED.
    players = pd.read_csv(TM / "players.csv", usecols=["player_id"])
    tg = pd.read_sql_query(
        "SELECT player_id,status,n_injuries,n_pages,reason FROM targets", con)
    old_counts = old.groupby("player_id").size().rename("n_injuries")
    cov = players.copy()
    cov["asked"] = False
    cov["n_injuries"] = pd.NA
    cov["source"] = "not_asked"

    orig_asked = set(old.player_id) | set(
        pd.read_csv(TM / "appearances.csv", usecols=["player_id"]).player_id)
    m = cov.player_id.isin(orig_asked)
    cov.loc[m, ["asked", "source"]] = [True, "original"]
    cov.loc[m, "n_injuries"] = cov.loc[m, "player_id"].map(old_counts).fillna(0)

    ok = tg[tg.status == "done"].set_index("player_id")
    m2 = cov.player_id.isin(ok.index)
    cov.loc[m2, ["asked", "source"]] = [True, "rescrape"]
    cov.loc[m2, "n_injuries"] = cov.loc[m2, "player_id"].map(ok.n_injuries)
    cov_path = ROOT / "Data" / "injury_coverage.csv"
    cov.to_csv(cov_path, index=False)

    print(f"wrote {out}         {len(merged):,} rows "
          f"({len(new):,} new, {len(old_keep):,} original)")
    print(f"wrote {cov_path}   {len(cov):,} players")
    print(f"  asked            : {cov.asked.sum():,}")
    print(f"  still not asked  : {(~cov.asked).sum():,}")
    print(f"  confirmed zero   : {(cov.asked & (cov.n_injuries==0)).sum():,}")
    print("\nPoint build_panel.py at injuries_v2.csv and use injury_coverage.csv")
    print("to define the modelling population.")


def cmd_selftest(args):
    """Verify the parser against pages whose contents we already know."""
    fetch = Fetcher(delay=1.5)
    ok = True
    try:
        print("1. multi-page player (Klose, id=10) - expect 3 pages, >30 rows")
        rows, pages = fetch.player(10, "miroslav-klose")
        print(f"   pages={pages}  rows={len(rows)}")
        ok &= pages >= 3 and len(rows) > 30
        print(f"   sample: {rows[0]}")
        bad = [r for r in rows if r["from_date"] and not
               re.match(r"^\d{4}-\d{2}-\d{2}$", r["from_date"])]
        print(f"   malformed dates: {len(bad)}")
        ok &= not bad
        spans = [r for r in rows if r["from_date"] and r["until_date"]
                 and r["until_date"] < r["from_date"]]
        print(f"   until < from: {len(spans)}")
        ok &= not spans

        print("\n2. player with NO injuries (id=997551) - expect 0 rows, no error")
        rows0, pages0 = fetch.player(997551, "vito-tezak")
        print(f"   pages={pages0}  rows={len(rows0)}")
        ok &= len(rows0) == 0

        print("\n3. never-scraped player who DOES have injuries (id=265079)")
        rows2, _ = fetch.player(265079, "mattia-del-favero")
        print(f"   rows={len(rows2)}  first={rows2[0] if rows2 else None}")
        ok &= len(rows2) > 0
    finally:
        fetch.close()
    print("\nSELFTEST", "PASSED" if ok else "FAILED")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    r = sub.add_parser("run")
    r.add_argument("--delay", type=float, default=2.0,
                   help="seconds between requests (default 2.0)")
    r.add_argument("--limit", type=int, default=None, help="stop after N players")
    r.set_defaults(fn=cmd_run)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("retry").set_defaults(fn=cmd_retry)
    sub.add_parser("export").set_defaults(fn=cmd_export)
    sub.add_parser("selftest").set_defaults(fn=cmd_selftest)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
