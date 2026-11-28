
# Corners & Cards Lab

A unified football statistics and prediction research platform
powered by GOAL API and Streamlit.

## Current features

- Live fixture retrieval
- Historical match results
- Full-match statistics
- First-half statistics
- Match cards and events
- Competition coverage inspection
- API rate-limit monitoring

## Planned prediction markets

- Full-match and first-half corners
- Home and away corners
- Full-match and first-half yellow cards
- Home and away yellow cards
- Pre-match and live probability estimates

## Installation

Install dependencies:

pip install -r requirements.txt

Configure your GOAL API key using Streamlit secrets.

Run locally:

streamlit run app.py

## Data integrity

Predictions will remain disabled until historical data
has been validated, models have been trained, and
chronological out-of-sample testing and calibration
have been completed.

Live predictions must account for match period,
match clock, current events, missing data and feed freshness.

Never use stale or incomplete data as if it were current.
