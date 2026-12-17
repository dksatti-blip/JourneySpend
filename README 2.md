# JourneySpend

JourneySpend is a customer-centric business-intelligence application for identifying prospective airline, hotel and restaurant customers over a 90-day planning horizon.

## What the application does

- Select one of two research sources:
  - **Kepler Research** — smoothed historical booking-rate estimates (empirical-Bayes smoothing).
  - **Bradley Associates** — a gradient-boosted decision-tree classifier.
- Filter by travel region, partner type and individual partner.
- Switch between **Observed Usage** and **Prospective Targets**.
- Download a partner-specific prospective customer list as an Excel `.xls` workbook.
- Reset the selected controls.

The central key throughout the application is `customer_id`. The prospective target list is customer-level; it is not a partner-only aggregate.

## Runtime-generated data

The hypothetical customer population and historical partner activity are generated in Python when the application starts. The prediction models are fitted in memory. The application does not create or depend on prebuilt customer spreadsheets, CSV exports, or saved probability files.

The generated population includes six travel regions, three partner categories, six partners per category, and customer attributes such as travel frequency, spend band, age band and loyalty status. The random seed is fixed so that results remain reproducible between restarts.

## Run locally on macOS

From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit will display a local URL, usually `http://localhost:8501`.

## Deploy to Streamlit Community Cloud

1. Create a GitHub repository and upload `app.py`, `requirements.txt`, and this README.
2. In Streamlit Community Cloud, create an app from that repository.
3. Set the main file path to `app.py`.
4. Deploy. The app generates its hypothetical data and trains both methods in memory when it starts.

For a corporate deployment, use the organization's approved Streamlit hosting environment and access controls.

## Android and iOS wrapper

The `mobile/` folder contains a Capacitor configuration for a native shell that opens the deployed Streamlit application. It requires a deployed HTTPS URL; the mobile app is a connected client, not an offline copy of the Python models.

1. Edit `mobile/capacitor.config.json` and replace `https://YOUR-STREAMLIT-APP.streamlit.app` with the actual deployed HTTPS URL.
2. Install Node.js and a current Xcode version for iOS builds. Android Studio is required for Android builds.
3. From the `mobile` folder run:

```bash
npm install
npx cap add android
npx cap add ios
npx cap sync
```

4. Open the native projects:

```bash
npx cap open android
npx cap open ios
```

Build and sign the apps using Android Studio and Xcode respectively. The iOS build must be performed on a Mac.

The mobile shell depends on an internet connection to reach the deployed Streamlit service. The Streamlit download control provides the partner-specific XLS export.

## Method notes

### Kepler Research

For each customer and partner, the customer's observed historical booking rate is smoothed toward a regional partner-level prior:

`smoothed_rate = (customer_bookings + prior_strength * segment_rate) / (customer_opportunities + prior_strength)`

The 90-day probability is then estimated from the smoothed rate and the customer's expected booking opportunities.

### Bradley Associates

A `HistGradientBoostingClassifier` is trained on the generated historical customer-partner examples. Its predicted probability is used as the estimated chance of at least one booking in the next 90 days.

These are two different hypothetical analytical approaches. The synthetic data is generated in memory and is not intended to represent real people or actual market research.

## Separate input-data component

See `JourneySpendInputs/README.md` and `JourneySpendInputs/input_data.py`. It downloads and parses the public UCI Online Retail source at app startup and returns a customer-level pandas table. Internet access is required. The source-derived fields are kept distinct from assumed travel profile attributes and hypothetical booking history.
