
import json
import sqlite3
from datetime import datetime, timezone


DB_PATH = "corners_cards.db"


def connect_db():
    connection = sqlite3.connect(DB_PATH)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS fixtures (
            fixture_id TEXT PRIMARY KEY,
            match_date TEXT,
            league TEXT,
            country TEXT,
            home_team TEXT,
            away_team TEXT,
            home_score TEXT,
            away_score TEXT,
            match_status TEXT,
            collected_at TEXT
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS statistics (
            fixture_id TEXT,
            period TEXT,
            stat_type TEXT,
            home_value REAL,
            away_value REAL,
            PRIMARY KEY (fixture_id, period, stat_type)
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS card_payloads (
            fixture_id TEXT PRIMARY KEY,
            card_count INTEGER,
            raw_json TEXT
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS collection_status (
            fixture_id TEXT PRIMARY KEY,
            status TEXT,
            error TEXT,
            updated_at TEXT
        )
    """)

    connection.commit()
    return connection


def parse_number(value):
    if value is None:
        return None

    value = str(value).strip().replace("%", "")

    if value == "":
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def extract_statistics(payload, fixture_id, period):
    """
    Expected GOAL API structure:
    payload.data.match.fullTime or firstHalf
    """

    rows = []

    if not isinstance(payload, dict):
        return rows

    data = payload.get("data", {})
    match = data.get("match", {})

    period_key = {
        "full": "fullTime",
        "first_half": "firstHalf"
    }[period]

    items = match.get(period_key, [])

    if not isinstance(items, list):
        return rows

    for item in items:
        if not isinstance(item, dict):
            continue

        stat_type = item.get("type")

        if not stat_type:
            continue

        rows.append((
            fixture_id,
            period,
            str(stat_type),
            parse_number(item.get("home")),
            parse_number(item.get("away"))
        ))

    return rows


def extract_card_count(payload):
    if not isinstance(payload, dict):
        return 0

    if isinstance(payload.get("count"), int):
        return payload["count"]

    data = payload.get("data", [])

    if isinstance(data, list):
        return len(data)

    grouped = payload.get("grouped", {})

    if isinstance(grouped, dict):
        cards = grouped.get("cards", [])
        if isinstance(cards, list):
            return len(cards)

    return 0


def save_fixture(connection, fixture):
    fixture_id = str(fixture.get("id", ""))

    if not fixture_id:
        return

    connection.execute("""
        INSERT OR REPLACE INTO fixtures (
            fixture_id,
            match_date,
            league,
            country,
            home_team,
            away_team,
            home_score,
            away_score,
            match_status,
            collected_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        fixture_id,
        str(fixture.get("matchDate", "")),
        str(fixture.get("leagueName", "")),
        str(fixture.get("countryName", "")),
        str(fixture.get("homeTeamName", "")),
        str(fixture.get("awayTeamName", "")),
        str(fixture.get("homeTeamScore", "")),
        str(fixture.get("awayTeamScore", "")),
        str(fixture.get("matchStatus", "")),
        datetime.now(timezone.utc).isoformat()
    ))

    connection.commit()


def is_collected(connection, fixture_id):
    row = connection.execute(
        """
        SELECT status
        FROM collection_status
        WHERE fixture_id = ?
        """,
        (fixture_id,)
    ).fetchone()

    return row is not None and row[0] == "complete"


def collect_fixture(connection, client, fixture):
    fixture_id = str(fixture.get("id", ""))

    if not fixture_id:
        return "error", "Missing fixture ID"

    save_fixture(connection, fixture)

    try:
        # Full-time statistics
        full_stats = client.get_statistics(
            fixture_id,
            half="full"
        )

        # First-half statistics
        first_stats = client.get_statistics(
            fixture_id,
            half="1half"
        )

        # Cards
        cards = client.get_cards(fixture_id)

        full_rows = extract_statistics(
            full_stats, fixture_id, "full"
        )

        first_rows = extract_statistics(
            first_stats, fixture_id, "first_half"
        )

        connection.executemany("""
            INSERT OR REPLACE INTO statistics (
                fixture_id,
                period,
                stat_type,
                home_value,
                away_value
            )
            VALUES (?, ?, ?, ?, ?)
        """, full_rows + first_rows)

        connection.execute("""
            INSERT OR REPLACE INTO card_payloads (
                fixture_id,
                card_count,
                raw_json
            )
            VALUES (?, ?, ?)
        """, (
            fixture_id,
            extract_card_count(cards),
            json.dumps(cards, ensure_ascii=False)
        ))

        connection.execute("""
            INSERT OR REPLACE INTO collection_status (
                fixture_id,
                status,
                error,
                updated_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            fixture_id,
            "complete",
            "",
            datetime.now(timezone.utc).isoformat()
        ))

        connection.commit()

        return "complete", {
            "full_statistics": len(full_rows),
            "first_half_statistics": len(first_rows),
            "cards": extract_card_count(cards)
        }

    except Exception as error:

        connection.execute("""
            INSERT OR REPLACE INTO collection_status (
                fixture_id,
                status,
                error,
                updated_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            fixture_id,
            "error",
            str(error),
            datetime.now(timezone.utc).isoformat()
        ))

        connection.commit()

        return "error", str(error)


def database_summary(connection):
    fixtures = connection.execute(
        "SELECT COUNT(*) FROM fixtures"
    ).fetchone()[0]

    completed = connection.execute(
        "SELECT COUNT(*) FROM collection_status WHERE status='complete'"
    ).fetchone()[0]

    errors = connection.execute(
        "SELECT COUNT(*) FROM collection_status WHERE status='error'"
    ).fetchone()[0]

    statistics = connection.execute(
        "SELECT COUNT(*) FROM statistics"
    ).fetchone()[0]

    cards = connection.execute(
        "SELECT COUNT(*) FROM card_payloads"
    ).fetchone()[0]

    return {
        "fixtures": fixtures,
        "completed": completed,
        "errors": errors,
        "statistics": statistics,
        "card_records": cards
    }