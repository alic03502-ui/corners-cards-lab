
import json
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from goal_api_client import GoalAPIClient, GoalAPIError


st.set_page_config(
    page_title="Corners & Cards Lab",
    page_icon="⚽",
    layout="wide"
)


def extract_items(payload):
    """Extract a list from common API response structures."""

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


def get_value(item, *keys, default=""):
    if not isinstance(item, dict):
        return default

    for key in keys:
        value = item.get(key)
        if value is not None:
            return value

    return default


def show_json(title, data):
    st.subheader(title)
    st.json(data, expanded=False)


st.title("⚽ Corners & Cards Lab")
st.caption("Unified football statistics and prediction research platform")

st.info(
    "Data collection and verification stage. "
    "Predictions are disabled until historical data, "
    "model training and out-of-sample validation are completed."
)


# API configuration
api_key = None

try:
    api_key = st.secrets["GOAL_API_KEY"]
except Exception:
    pass


if not api_key:
    st.error(
        "GOAL API key is not configured. "
        "Add GOAL_API_KEY to Streamlit Cloud secrets."
    )
    st.stop()


client = GoalAPIClient(api_key)


# Sidebar
st.sidebar.title("Project controls")
st.sidebar.caption("GOAL API connection")

if st.sidebar.button("Check API connection"):
    try:
        status = client.get("/public/status")
        st.sidebar.success("API service responded.")
        st.sidebar.json(status)
    except GoalAPIError as error:
        st.sidebar.error(str(error))


tabs = st.tabs([
    "Live matches",
    "Historical results",
    "Coverage",
    "Model roadmap"
])


# TAB 1: LIVE MATCHES
with tabs[0]:

    st.header("Live matches")
    st.write(
        "Retrieve currently live fixtures and inspect their "
        "match statistics, cards and events."
    )

    if st.button("Refresh live matches", type="primary"):
        try:
            result = client.get_live_fixtures()
            st.session_state["live_data"] = result
            st.session_state["live_refresh_error"] = None

        except GoalAPIError as error:
            st.session_state["live_refresh_error"] = str(error)

    if st.session_state.get("live_refresh_error"):
        st.error(st.session_state["live_refresh_error"])

    live_data = st.session_state.get("live_data")

    if live_data is not None:

        fixtures = extract_items(live_data)

        st.metric("Fixtures returned", len(fixtures))

        if fixtures:
            labels = []

            for index, fixture in enumerate(fixtures):
                home = get_value(
                    fixture,
                    "homeTeamName",
                    "homeTeam",
                    "home",
                    default="Home"
                )

                away = get_value(
                    fixture,
                    "awayTeamName",
                    "awayTeam",
                    "away",
                    default="Away"
                )

                fixture_id = get_value(
                    fixture,
                    "id",
                    "fixtureId",
                    default=index
                )

                labels.append(
                    f"{home} vs {away} | ID: {fixture_id}"
                )

            selected_label = st.selectbox(
                "Choose a live match",
                labels
            )

            selected_index = labels.index(selected_label)
            selected_fixture = fixtures[selected_index]

            fixture_id = get_value(
                selected_fixture,
                "id",
                "fixtureId"
            )

            st.subheader("Selected fixture")
            show_json("Fixture information", selected_fixture)

            if fixture_id != "":
                detail_columns = st.columns(3)

                with detail_columns[0]:
                    if st.button("Load match statistics"):
                        try:
                            full = client.get_statistics(
                                fixture_id, "full"
                            )
                            first_half = client.get_statistics(
                                fixture_id, "1half"
                            )

                            st.session_state["match_full_stats"] = full
                            st.session_state["match_first_stats"] = first_half

                        except GoalAPIError as error:
                            st.error(str(error))

                with detail_columns[1]:
                    if st.button("Load cards"):
                        try:
                            st.session_state["match_cards"] = (
                                client.get_cards(fixture_id)
                            )
                        except GoalAPIError as error:
                            st.error(str(error))

                with detail_columns[2]:
                    if st.button("Load events"):
                        try:
                            st.session_state["match_events"] = (
                                client.get_events(fixture_id)
                            )
                        except GoalAPIError as error:
                            st.error(str(error))

                if "match_full_stats" in st.session_state:
                    show_json(
                        "Full-match statistics",
                        st.session_state["match_full_stats"]
                    )

                if "match_first_stats" in st.session_state:
                    show_json(
                        "First-half statistics",
                        st.session_state["match_first_stats"]
                    )

                if "match_cards" in st.session_state:
                    show_json(
                        "Cards",
                        st.session_state["match_cards"]
                    )

                if "match_events" in st.session_state:
                    show_json(
                        "Match events",
                        st.session_state["match_events"]
                    )

        else:
            st.warning(
                "The API responded, but no fixtures were extracted. "
                "Inspect the raw response below."
            )
            show_json("Raw API response", live_data)


# TAB 2: HISTORICAL RESULTS
with tabs[1]:

    st.header("Historical results")

    st.write(
        "Retrieve completed match results for future model training "
        "and historical analysis."
    )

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

    result_limit = st.selectbox(
        "Maximum results",
        [50, 100, 250, 500],
        index=1
    )

    if st.button("Load historical results", type="primary"):

        if start_date > end_date:
            st.error("Start date must be before end date.")

        else:
            try:
                historical = client.get_results(
                    start_date.isoformat(),
                    end_date.isoformat(),
                    result_limit
                )

                st.session_state["historical_data"] = historical

            except GoalAPIError as error:
                st.error(str(error))

    historical_data = st.session_state.get("historical_data")

    if historical_data is not None:

        results = extract_items(historical_data)

        st.metric("Results returned", len(results))

        if results:
            st.dataframe(
                pd.json_normalize(results),
                use_container_width=True
            )
        else:
            show_json("Raw historical response", historical_data)


# TAB 3: COVERAGE
with tabs[2]:

    st.header("Competition coverage")

    st.write(
        "Check which leagues and countries are supported by GOAL API."
    )

    if st.button("Load API coverage"):

        try:
            coverage = client.get_coverage()
            st.session_state["coverage_data"] = coverage

        except GoalAPIError as error:
            st.error(str(error))

    coverage_data = st.session_state.get("coverage_data")

    if coverage_data is not None:
        show_json("Available coverage", coverage_data)


# TAB 4: MODEL ROADMAP
with tabs[3]:

    st.header("Unified prediction model")

    st.write(
        "The same prediction system will estimate all requested "
        "corner and yellow-card markets."
    )

    st.subheader("Markets to support")

    markets = [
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
    ]

    for market in markets:
        st.write("•", market)

    st.subheader("Development stages")

    stages = [
        "GOAL API connection",
        "Historical data collection",
        "Data quality and coverage verification",
        "Feature engineering",
        "Unified model training",
        "Chronological out-of-sample backtesting",
        "Probability calibration",
        "Live prediction engine",
        "Monitoring and model updates",
    ]

    for index, stage in enumerate(stages, start=1):
        st.write(f"{index}. {stage}")

    st.warning(
        "No predictions or betting recommendations are generated "
        "in this initial version."
    )


# API rate-limit information
with st.expander("API rate-limit information"):

    st.json(client.rate_limit)

    st.caption(
        "Rate-limit values are populated after authenticated API requests."
    )


st.divider()

st.caption(
    "Corners & Cards Lab | Data verification build"
)
