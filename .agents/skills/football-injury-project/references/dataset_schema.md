# Dataset Schema & Relational Architecture Reference

This reference document outlines the complete relational data ecosystem (all 15 tables in `datasets/`), primary/foreign keys, column definitions, data integrity checks, and cross-table join pathways for football data science projects.

---

## 1. Relational Map & Core Keys

The dataset ecosystem links individual match events, player biographies, longitudinal valuations, transfers, and medical logs through consistent integer entity identifiers:

```text
[competitions.csv] (competition_id)
        │
        ├── [games.csv] (game_id, home/away_club_id, competition_id)
        │       ├── [club_games.csv] (game_id, club_id)
        │       ├── [game_events.csv] (game_event_id, game_id, player_id, club_id)
        │       ├── [game_lineups.csv] (game_lineups_id, game_id, player_id, club_id)
        │       └── [appearances.csv] (appearance_id, game_id, player_id, player_club_id)
        │
[clubs.csv] (club_id, domestic_competition_id)
        │
        ├── [transfers.csv] (player_id, from_club_id, to_club_id)
        ├── [player_valuations.csv] (player_id, current_club_id, date)
        └── [players.csv] (player_id, current_club_id, current_national_team_id)
                │
                ├── [injuries_v2.csv] (player_id, from_date, until_date)
                ├── [injuries.csv] (player_id, from_date, until_date)
                └── [injury_coverage.csv] (player_id, asked, n_injuries)

[countries.csv] (country_id) ── [national_teams.csv] (national_team_id, country_id)
```

### Primary Entity Keys
- **Player**: `player_id` (Transfermarkt integer id)
- **Club**: `club_id` / `from_club_id` / `to_club_id` / `home_club_id` / `away_club_id`
- **Game / Match**: `game_id`
- **Competition / League**: `competition_id` (e.g., `'GB1'` Premier League, `'ES1'` La Liga, `'CL'` Champions League)
- **Appearance**: `appearance_id`
- **Country**: `country_id`

---

## 2. Table Specifications by Analytical Domain

### Domain A: Player Health, Absences & Scraping Audit

#### 1. `injuries_v2.csv` (Primary Medical & Injury Log - 149,364 rows)
Contains audited historical records of individual injury spells per player scraped from Transfermarkt.
- `player_id` (`int64`): Unique player identifier.
- `season` (`string`): Season label when injury was sustained (e.g., `"23/24"`).
- `injury_reason` (`string`): Clinical description or absence reason.
- `from_date` (`string / ISO date`): Inception date of injury (`YYYY-MM-DD`).
- `until_date` (`string / ISO date`): Recovery date (`YYYY-MM-DD`). Nullable if ongoing or unrecorded.
- `days_missed` (`float64`): Calendar days absent due to injury.
- `games_missed` (`float64`): Official competitive matches missed during spell.
- `scrape_source` (`string`): Extraction stage provenance (`"original"` or `"rescrape"`).

#### 2. `injuries.csv` (Legacy Base Injury Table - 113,173 rows)
Earlier scrape schema before rescrape expansion. Contains `player_id`, `season`, `injury_reason`, `from_date`, `until_date`, `days_missed`, and `games_missed`.

#### 3. `injury_coverage.csv` (Audit & Completeness Table - 50,151 rows)
Audit log tracking the completeness of scraped Transfermarkt profiles.
- `player_id` (`int64`): Unique player identifier.
- `asked` (`bool`): Whether the profile was queried on Transfermarkt.
- `n_injuries` (`float64`): Total distinct injury spells identified.
- `source` (`string`): Extraction phase (`"original"` or `"rescrape"`).

---

### Domain B: Player Demographics & Valuations

#### 4. `players.csv` (Master Player Registry - 50,149 rows)
Core biographical and sporting attributes for all monitored athletes.
- `player_id` (`int64`, PK): Unique player identifier.
- `first_name`, `last_name`, `name` (`string`): Player names.
- `date_of_birth` (`string / date`): Birth date (used to calculate dynamic age).
- `country_of_birth`, `city_of_birth`, `country_of_citizenship` (`string`): Nationality and origin.
- `position` (`string`): Broad tactical position (`"Defender"`, `"Midfield"`, `"Attack"`, `"Goalkeeper"`).
- `sub_position` (`string`): Granular position (`"Centre-Back"`, `"Central Midfield"`, `"Right Winger"`, etc.).
- `foot` (`string`): Dominant foot (`"left"`, `"right"`, `"both"`).
- `height_in_cm` (`float64`): Stature in centimeters.
- `current_club_id` (`int64`, FK): Current club identifier.
- `current_club_name`, `current_club_domestic_competition_id` (`string`): Current club and league.
- `market_value_in_eur` (`float64`): Most recent Transfermarkt market value estimate.
- `highest_market_value_in_eur` (`float64`): Career peak market value.
- `contract_expiration_date` (`string / date`): End date of active club contract.
- `agent_name` (`string`): Representing sports agency.
- `international_caps`, `international_goals` (`float64`): Senior international record.
- `current_national_team_id` (`float64`, FK): Linked national squad.
- `last_season` (`int64`): Most recent active season in dataset.

#### 5. `player_valuations.csv` (Historical Valuation Series - 530,000+ rows)
Time-series tracking player valuation revisions over time.
- `player_id` (`int64`, FK): Links to `players.csv`.
- `date` (`string / date`): Valuation update date (`YYYY-MM-DD`).
- `market_value_in_eur` (`float64`): Market value assigned at that timestamp.
- `current_club_id` (`int64`, FK): Club affiliation at valuation date.
- `current_club_name` (`string`): Club name.
- `player_club_domestic_competition_id` (`string`, FK): Domestic league tier.

---

### Domain C: Transfer Economics & Club Finances

#### 6. `transfers.csv` (Historical Transfer Registry - 80,000+ rows)
Records of player movements, loans, and fee transactions.
- `player_id` (`int64`, FK): Transferred player.
- `player_name` (`string`): Player name.
- `transfer_date` (`string / date`): Effective transfer date.
- `transfer_season` (`string`): Transfer window season (`"21/22"`, `"22/23"`).
- `from_club_id`, `to_club_id` (`int64`, FK): Originating and receiving clubs.
- `from_club_name`, `to_club_name` (`string`): Club names.
- `transfer_fee` (`float64`): Transfer fee in EUR (`0.0` for free transfers/loans, null if undisclosed).
- `market_value_in_eur` (`float64`): Player market value at transfer moment.

#### 7. `clubs.csv` (Club Master Registry - 426 rows)
Organizational, infrastructural, and financial metadata per club.
- `club_id` (`int64`, PK): Unique club identifier.
- `name`, `club_code` (`string`): Club branding.
- `domestic_competition_id` (`string`, FK): Primary domestic league (links to `competitions.csv`).
- `total_market_value` (`float64`): Aggregate squad market value in EUR.
- `squad_size` (`int64`): Total registered players.
- `average_age` (`float64`): Mean squad age.
- `foreigners_number`, `foreigners_percentage` (`float64`): International player composition.
- `national_team_players` (`int64`): Active senior internationals on roster.
- `stadium_name` (`string`), `stadium_seats` (`int64`): Venue capacity.
- `net_transfer_record` (`string`): Historical net transfer balance (e.g., `"+€45.00m"`).
- `coach_name` (`string`): Current manager.
- `last_season` (`int64`): Most recent active season recorded.

---

### Domain D: Match Play, Workload & Tactical Logs

#### 8. `appearances.csv` (Player Match Workload - 1,500,000+ rows)
Granular player performance log for every individual fixture appearance.
- `appearance_id` (`string`, PK): Unique appearance record key.
- `game_id` (`int64`, FK): Associated match (links to `games.csv`).
- `player_id` (`int64`, FK): Athlete involved (links to `players.csv`).
- `player_club_id` (`int64`, FK): Club the athlete represented in this fixture.
- `player_current_club_id` (`int64`, FK): Player's modern club.
- `date` (`string / date`): Match date.
- `competition_id` (`string`, FK): Competition.
- `minutes_played` (`int64`): Duration on pitch ($0 - 120$ minutes).
- `goals`, `assists` (`int64`): Scoring output.
- `yellow_cards`, `red_cards` (`int64`): Disciplinary cards received.

#### 9. `game_lineups.csv` (Squad Selections & Bench - 2,500,000+ rows)
Starting XI rosters, designated bench substitutes, and jersey numbers.
- `game_lineups_id` (`string`, PK): Roster record key.
- `game_id` (`int64`, FK): Match identifier.
- `player_id` (`int64`, FK): Athlete.
- `club_id` (`int64`, FK): Club.
- `type` (`string`): Roster role (`"starting_lineup"` vs. `"substitutes"`).
- `position` (`string`): Assigned tactical role.
- `number` (`string`): Squad shirt number.
- `team_captain` (`int64`): Captaincy flag ($1$ if captain, $0$ otherwise).

#### 10. `game_events.csv` (Timeline & Incident Logs - 700,000+ rows)
Sequential in-game events (goals, cards, substitutions).
- `game_event_id` (`string`, PK): Unique event key.
- `game_id` (`int64`, FK): Match identifier.
- `minute` (`int64`): Clock minute ($1 - 120$).
- `type` (`string`): Event classification (`"Goals"`, `"Cards"`, `"Substitutions"`).
- `club_id` (`int64`, FK): Involved club.
- `player_id` (`int64`, FK): Primary player involved.
- `player_in_id` (`float64`, FK): Incoming player (for substitution events).
- `player_assist_id` (`float64`, FK): Assisting player.
- `description` (`string`): Commentary or detail string.

#### 11. `games.csv` (Match Metadata & Outcomes - 70,000+ rows)
Comprehensive match summaries, formations, managers, and scores.
- `game_id` (`int64`, PK): Match identifier.
- `competition_id` (`string`, FK): League/tournament.
- `season` (`int64`): Season year (e.g., `2023`).
- `round` (`string`): Matchday or knockout stage round.
- `date` (`string / date`): Match kickoff date.
- `home_club_id`, `away_club_id` (`int64`, FK): Competing clubs.
- `home_club_name`, `away_club_name` (`string`): Club names.
- `home_club_goals`, `away_club_goals` (`int64`): Final scoreline.
- `home_club_position`, `away_club_position` (`float64`): Pre-match league table positions.
- `home_club_manager_name`, `away_club_manager_name` (`string`): Head coaches.
- `home_club_formation`, `away_club_formation` (`string`): Tactical formations (e.g., `"4-3-3"`, `"3-5-2"`).
- `stadium` (`string`), `attendance` (`float64`): Venue and gate count.
- `referee` (`string`): Match official.
- `aggregate` (`string`): Two-leg aggregate score if applicable.
- `competition_type` (`string`): `"domestic_league"`, `"domestic_cup"`, or `"international_cup"`.

#### 12. `club_games.csv` (Team-Centric Fixture View - 140,000+ rows)
Dual-row representation per game (one row per club) for direct team modeling.
- `game_id` (`int64`, FK): Match identifier.
- `club_id` (`int64`, FK): Focus club.
- `opponent_id` (`int64`, FK): Opponent club.
- `own_goals`, `opponent_goals` (`int64`): Score from club perspective.
- `hosting` (`string`): `"Home"` vs. `"Away"`.
- `is_win` (`int64`): Binary outcome flag ($1$ win, $0$ draw or loss).
- `own_manager_name`, `opponent_manager_name` (`string`): Opposing managers.

---

### Domain E: Competitions, Countries & International

#### 13. `competitions.csv` (Tournaments & Leagues - 43 rows)
League tiers, confederation bodies, and competition codes.
- `competition_id` (`string`, PK): Code (e.g., `'GB1'`, `'L1'`, `'IT1'`, `'CL'`).
- `name` (`string`): Competition name (e.g., `"Premier League"`, `"UEFA Champions League"`).
- `type` (`string`): `"domestic_league"`, `"domestic_cup"`, `"other"`.
- `country_id` (`int64`, FK): Host nation identifier.
- `country_name` (`string`): Host nation.
- `confederation` (`string`): Governing body (`"europa"`, `"conmebol"`, etc.).
- `total_clubs` (`int64`): Competing team quota.

#### 14. `countries.csv` (Geographic Context - 170+ rows)
Nation-level football demographics.
- `country_id` (`int64`, PK): Country identifier.
- `country_name`, `country_code` (`string`): Nation names and ISO codes.
- `confederation` (`string`): FIFA confederation.
- `total_clubs`, `total_players` (`int64`): Scale of domestic representation.
- `average_age` (`float64`): National domestic player age mean.

#### 15. `national_teams.csv` (International Squads - 80+ rows)
Senior national squad registries and FIFA rankings.
- `national_team_id` (`int64`, PK): National team identifier.
- `name`, `team_code` (`string`): National team branding.
- `country_id` (`int64`, FK): Origin country.
- `fifa_ranking` (`float64`): Global FIFA standing.
- `total_market_value` (`float64`): Squad aggregate value.
- `coach_name` (`string`): National manager.

---

## 3. Data Inconsistencies & Cleaning Requirements

Across all 15 tables, notebooks must handle the following empirical data artifacts:

1. **Medical & Injury Dates**:
   - Verify `from_date <= until_date`. Drop or invert corrupt date records where onset is logged after recovery.
   - Non-positive absence durations (`days_missed <= 0`) must be excluded from severity modeling.
   - Ongoing or null `until_date` values should be handled through right-censoring in survival analysis or imputed using category medians.

2. **Missing Match Absences (`games_missed`)**:
   - `games_missed` nulls occur naturally during offseason/international breaks when players are injured but no club fixtures take place. Impute as `0.0` when `days_missed > 0`.

3. **Injury Taxonomy Harmonization**:
   - Raw `injury_reason` contains 500+ unstandardized free-text strings. Harmonize into standard 5 tiers:
     * **Muscle / Soft-Tissue**: Hamstring, calf, adductor, quadriceps, muscle strain, groin.
     * **Ligament / Joint**: ACL, MCL, syndesmosis, meniscus, ankle sprain, knee joint.
     * **Skeletal / Fracture**: Bone fracture, metatarsal, fibula, cheekbone.
     * **Impact / Contact Knock**: Contusion, collision, bruise, concussion.
     * **Illness / Non-Physical**: Virus, infection, illness, fitness deficit, rest.

4. **Transfers & Valuations Financial Units**:
   - `transfer_fee` is recorded as `NaN` or `0.0` for loan agreements, youth academy promotions, and free transfers. Filter or handle separately when modeling transfer fee inflation.
   - Market values and transfer fees span 4 orders of magnitude (€10k to €200M). Always apply logarithmic transformations ($\log_{10}(\text{value} + 1)$) for linear and neural modeling.

5. **Temporal Alignment & Leakage Prevention**:
   - When joining `appearances.csv` or `player_valuations.csv` with target injury or transfer events, only aggregate historical fixtures occurring **strictly before** the observation event timestamp (`appearance.date < event.from_date`).
