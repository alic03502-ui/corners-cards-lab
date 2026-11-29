
import io
import sqlite3
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from goal_api_client import GoalAPIClient, GoalAPIError
from data_collector import (
    connect_db,
    collect_fixture,
    database_summary,
    is_collected,
    DB_PATH
)


st.set_page_config(
    page_title="Corners & Cards Lab",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ Corners & Cards Lab")
st.caption("Unified football statistics and prediction research")


# Secure API key
try:
    api_key = st.secrets["GOAL_API_KEY"]
except Exception:
    api_key = None

if not api_key:
    st.error("GOAL_API_KEY is missing from Streamlit Secrets.")
    st.stop()

client = GoalAPIClient(api_key)
db = connect_db()


def extract_items(payload):
    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        for key in ("data", "fixtures", "results", "items"):
            value = payload.get(key)

            if isinstance(value, list):
                return value

            if isinstance(value, dict):
                nested = extract_items(value)
                if nested:
                    return nested

    return []


def show_raw(title, payload):
    with st.expander(title):
        st.json(payload, expanded=True)


tabs = st.tabs([
    "Live matches",
    "Historical results",
    "Data collector",
    "Database",
    "Coverage",
    "Model status"
])


# --------------------------------------------------
# LIVE MATCHES
# --------------------------------------------------

with tabs[0]:

    st.header("Live matches")

    if st.button("Refresh live matches"):
        try:
            st.session_state["live_data"] = (
                client.get_live_fixtures()
            )
            st.session_state.pop("live_error", None)

        except GoalAPIError as error:
            st.session_state["live_error"] = str(error)

    if st.session_state.get("live_error"):
        st.error(st.session_state["live_error"])

    live_data = st.session_state.get("live_data")

    if live_data is not None:

        fixtures = extract_items(live_data)

        st.metric("Live fixtures returned", len(fixtures))

        if fixtures:
            labels = []

            for index, fixture in enumerate(fixtures):
                home = fixture.get(
                    "homeTeamName", "Home"
                )
                away = fixture.get(
                    "awayTeamName", "Away"
                )
                fixture_id = fixture.get(
                    "id", fixture.get("fixtureId", index)
                )

                labels.append(
                    f"{home} vs {away} | {fixture_id}"
                )

            selected = st.selectbox(
                "Select a match",
                range(len(labels)),
                format_func=lambda i: labels[i]
            )

            fixture = fixtures[selected]
            fixture_id = fixture.get(
                "id", fixture.get("fixtureId")
            )

            st.json(fixture, expanded=True)

            if fixture_id:
                c1, c2, c3 = st.columns(3)

                with c1:
                    if st.button("Full statistics"):
                        try:
                            result = client.get_statistics(
                                fixture_id, "full"
                            )
                            st.session_state["live_full"] = result
                        except GoalAPIError as error:
                            st.error(str(error))

                with c2:
                    if st.button("First-half statistics"):
                        try:
                            result = client.get_statistics(
                                fixture_id, "1half"
                            )
                            st.session_state["live_first"] = result
                        except GoalAPIError as error:
                            st.error(str(error))

                with c3:
                    if st.button("Cards"):
                        try:
                            result = client.get_cards(fixture_id)
                            st.session_state["live_cards"] = result
                        except GoalAPIError as error:
                            st.error(str(error))

                if "live_full" in st.session_state:
                    show_raw(
                        "Full-match statistics",
                        st.session_state["live_full"]
                    )

                if "live_first" in st.session_state:
                    show_raw(
                        "First-half statistics",
                        st.session_state["live_first"]
                    )

                if "live_cards" in st.session_state:
                    show_raw(
                        "Cards",
                        st.session_state["live_cards"]
                    )


# --------------------------------------------------
# HISTORICAL RESULTS
# --------------------------------------------------

with tabs[1]:

    st.header("Historical results")

    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "Start date",
            value=date.today() - timedelta(days=30)
        )

    with col2:
        end_date = st.date_input(
            "End date",
            value=date.today()
        )

    limit = st.selectbox(
        "Matches per request",
        [50, 100, 250, 500],
        index=3
    )

    offset = st.number_input(
        "Starting offset",
        min_value=0,
        value=0,
        step=100
    )

    if st.button("Load historical results"):

        if start_date > end_date:
            st.error("Invalid date range.")

        else:
            try:
                result = client.get_results(
                    start_date.isoformat(),
                    end_date.isoformat(),
                    int(limit),
                    int(offset)
                )

                st.session_state["historical_data"] = result

            except GoalAPIError as error:
                st.error(str(error))

    historical = st.session_state.get("historical_data")

    if historical is not None:
        results = extract_items(historical)

        st.metric("Matches returned", len(results))

        if results:
            st.dataframe(
                pd.json_normalize(results),
                use_container_width=True
            )

            csv_data = pd.json_normalize(results).to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "Download historical CSV",
                csv_data,
                "historical_results.csv",
                "text/csv"
            )
        else:
            show_raw("Raw historical response", historical)


# --------------------------------------------------
# DATA COLLECTOR
# --------------------------------------------------

with tabs[2]:

    st.header("Historical data collector")

    st.write(
        "Upload a GOAL API historical results CSV. "
        "The collector will retrieve full statistics, "
        "first-half statistics and card records by fixture ID."
    )

    uploaded = st.file_uploader(
        "Upload historical results CSV",
        type=["csv"],
        key="historical_csv"
    )

    if uploaded is not None:

        try:
            source_df = pd.read_csv(uploaded)

            if "id" not in source_df.columns:
                st.error(
                    "The CSV does not contain the required 'id' column."
                )

            else:
                st.success(
                    f"Loaded {len(source_df)} rows from your CSV."
                )

                if "matchStatus" in source_df.columns:
                    finished = source_df[
                        source_df["matchStatus"]
                        .astype(str)
                        .str.upper()
                        .eq("FINISHED")
                    ].copy()
                else:
                    finished = source_df.iloc[0:0].copy()

                st.metric(
                    "Finished matches eligible for collection",
                    len(finished)
                )

                st.caption(
                    "Awarded, live, scheduled and other statuses "
                    "are excluded from this training-data collection."
                )

                batch_size = st.selectbox(
                    "Matches to collect per batch",
                    [5, 10, 20, 25],
                    index=1
                )

                if st.button(
                    "Collect next batch",
                    type="primary"
                ):

                    eligible = finished[
                        finished["id"].notna()
                    ]

                    pending = []

                    for _, row in eligible.iterrows():
                        fixture = row.to_dict()
                        fixture_id = str(fixture["id"])

                        if not is_collected(db, fixture_id):
                            pending.append(fixture)

                    batch = pending[:int(batch_size)]

                    if not batch:
                        st.success(
                            "No pending finished matches remain."
                        )

                    else:
                        progress = st.progress(0)
                        status_text = st.empty()

                        completed_count = 0
                        error_count = 0

                        for index, fixture in enumerate(batch):

                            home = fixture.get(
                                "homeTeamName", "Home"
                            )
                            away = fixture.get(
                                "awayTeamName", "Away"
                            )

                            status_text.write(
                                f"Collecting {home} vs {away} "
                                f"({index + 1}/{len(batch)})"
                            )

                            status, details = collect_fixture(
                                db,
                                client,
                                fixture
                            )

                            if status == "complete":
                                completed_count += 1
                            else:
                                error_count += 1

                            progress.progress(
                                (index + 1) / len(batch)
                            )

                        status_text.write("Batch finished.")

                        st.success(
                            f"Collected: {completed_count} | "
                            f"Errors: {error_count}"
                        )

                        st.rerun()

                st.caption(
                    "Matches already collected successfully are skipped. "
                    "Failed matches can be retried."
                )

        except Exception as error:
            st.error(f"Could not read CSV: {error}")


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

with tabs[3]:

    st.header("Historical database")

    summary = database_summary(db)

    a, b, c = st.columns(3)

    a.metric("Fixtures saved", summary["fixtures"])
    b.metric("Successfully collected", summary["completed"])
    c.metric("Collection errors", summary["errors"])

    a, b = st.columns(2)

    a.metric("Statistics rows", summary["statistics"])
    b.metric("Card payloads", summary["card_records"])

    st.subheader("Corner statistics coverage")

    corner_rows = pd.read_sql_query(
        """
        SELECT period, COUNT(*) AS records
        FROM statistics
        WHERE LOWER(stat_type) = 'corners'
        GROUP BY period
        """,
        db
    )

    if not corner_rows.empty:
        st.dataframe(
            corner_rows,
            use_container_width=True
        )
    else:
        st.info("No corner statistics collected yet.")

    st.subheader("Statistics preview")

    preview = pd.read_sql_query(
        "SELECT * FROM statistics LIMIT 100",
        db
    )

    if not preview.empty:
        st.dataframe(
            preview,
            use_container_width=True
        )

    st.subheader("Card payload preview")

    card_preview = pd.read_sql_query(
        """
        SELECT fixture_id, card_count
        FROM card_payloads
        LIMIT 100
        """,
        db
    )

    if not card_preview.empty:
        st.dataframe(
            card_preview,
            use_container_width=True
        )

    db.commit()

    with open(DB_PATH, "rb") as database_file:
        database_bytes = database_file.read()

    st.download_button(
        "Download SQLite database backup",
        database_bytes,
        "corners_cards.db",
        "application/octet-stream"
    )


# --------------------------------------------------
# COVERAGE
# --------------------------------------------------

with tabs[4]:

    st.header("GOAL API coverage")

    if st.button("Load competition coverage"):
        try:
            st.session_state["coverage"] = client.get_coverage()
        except GoalAPIError as error:
            st.error(str(error))

    if "coverage" in st.session_state:
        show_raw(
            "Coverage response",
            st.session_state["coverage"]
        )


# --------------------------------------------------
# MODEL STATUS
# --------------------------------------------------

with tabs[5]:

    st.header("Prediction model status")

    st.warning(
        "Predictions are not enabled yet. Historical outcomes "
        "must be collected, validated and tested before training."
    )

    st.write("Planned markets:")

    for market in [
        "Full-match total corners",
        "Full-match home corners",
        "Full-match away corners",
        "First-half total corners",
        "First-half home corners",
        "First-half away corners",
        "Full-match total yellow cards",
        "Full-match home yellow cards",
        "Full-match away yellow cards",
        "First-half total yellow cards",
        "First-half home yellow cards",
        "First-half away yellow cards",
    ]:
        st.write("•", market)

    st.info(
        "Next: validate card event types, build target labels, "
        "train models and perform chronological backtesting."
    )


st.divider()
st.caption("Corners & Cards Lab | Historical collection build")