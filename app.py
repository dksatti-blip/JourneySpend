from __future__ import annotations

from io import BytesIO
from typing import Dict, Tuple

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline

from JourneySpendInputs.input_data import create_customer_inputs

APP_TITLE = "JourneySpend"
SEED = 20261216

REGIONS = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania"]
PARTNERS = {
    "Airlines": [
        "Meridian Air", "Northstar Airways", "Coastal Connect",
        "SkyBridge Airlines", "Atlas Wings", "Pacific Horizon"
    ],
    "Hotels": [
        "Crescent Hotels", "Harborview Suites", "Summit Stays",
        "Palm Grove Resorts", "MetroLodge", "Aurora Collection"
    ],
    "Restaurants": [
        "Olive & Ember", "Spice Route Kitchen", "The Copper Table",
        "Harbor Grill", "Saffron House", "Green Fork"
    ],
}
PARTNER_TYPE_NAMES = {"Airlines": "Airline", "Hotels": "Hotel", "Restaurants": "Restaurant"}


def _build_runtime_data(seed: int = SEED) -> Tuple[pd.DataFrame, pd.DataFrame, Pipeline]:
    """Fetch a public customer base, then generate hypothetical partner activity in memory."""
    rng = np.random.default_rng(seed)
    customers = create_customer_inputs(customer_limit=1800, seed=seed)
    customer_ids = customers["customer_id"].tolist()
    region = customers["region"].to_numpy()
    age_band = customers["age_band"].to_numpy()
    travel_frequency = customers["travel_frequency"].to_numpy()
    spend_band = customers["spend_band"].to_numpy()
    loyalty = customers["loyalty_status"].to_numpy()
    partner_rows = []
    for partner_type, partner_names in PARTNERS.items():
        for partner_index, partner in enumerate(partner_names):
            base_rate = 0.035 + 0.012 * (partner_index % 3)
            type_factor = {"Airlines": 1.00, "Hotels": 0.90, "Restaurants": 1.18}[partner_type]
            for i in range(len(customers)):
                freq_score = {"Low": 0.65, "Medium": 1.0, "High": 1.55}[travel_frequency[i]]
                spend_score = {"Value": 0.82, "Standard": 1.0, "Premium": 1.28}[spend_band[i]]
                loyalty_score = 1.12 if loyalty[i] == "Member" else 0.94
                region_score = {"Africa": 0.93, "Asia": 1.06, "Europe": 1.04, "North America": 1.02, "South America": 0.96, "Oceania": 1.01}.get(region[i], 1.0)
                opportunities = max(1, min(int(rng.integers(1, 9) * freq_score), 14))
                affinity = rng.lognormal(mean=0.0, sigma=0.30)
                rate = np.clip(base_rate * type_factor * freq_score * spend_score * loyalty_score * region_score * affinity, 0.006, 0.48)
                bookings = int(rng.binomial(opportunities, rate))
                future_opps = max(1, int(round(freq_score * rng.uniform(0.8, 2.4))))
                label = int(rng.random() < (1.0 - (1.0 - rate) ** future_opps))
                partner_rows.append({"customer_id":customer_ids[i], "region":region[i], "age_band":age_band[i], "travel_frequency":travel_frequency[i], "spend_band":spend_band[i], "loyalty_status":loyalty[i], "partner_type":partner_type, "partner":partner, "historical_opportunities":opportunities, "historical_bookings":bookings, "future_opportunities":future_opps, "booked_next_90d":label})
    history = pd.DataFrame(partner_rows)
    categorical = ["region", "age_band", "travel_frequency", "spend_band", "loyalty_status", "partner_type", "partner"]
    numeric = ["historical_opportunities", "historical_bookings", "future_opportunities"]
    preprocessor = ColumnTransformer([("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical), ("numeric", "passthrough", numeric)])
    model = Pipeline([("preprocessor", preprocessor), ("classifier", HistGradientBoostingClassifier(max_iter=90, learning_rate=0.08, max_leaf_nodes=15, l2_regularization=1.5, random_state=seed))])
    features = categorical + numeric
    model.fit(history[features], history["booked_next_90d"])
    return customers, history, model


@st.cache_resource(show_spinner="Preparing customer history and prediction models…")
def load_runtime_data():
    return _build_runtime_data()


def add_predictions(history: pd.DataFrame, model: Pipeline) -> pd.DataFrame:
    data = history.copy()
    # Kepler: empirical-Bayes smoothing of each customer's historical rate
    # toward the region + partner booking rate.
    segment = (
        data.groupby(["region", "partner_type", "partner"], observed=True)
        .agg(
            segment_bookings=("historical_bookings", "sum"),
            segment_opportunities=("historical_opportunities", "sum"),
        )
        .reset_index()
    )
    segment["segment_prior"] = (
        (segment["segment_bookings"] + 2.0)
        / (segment["segment_opportunities"] + 2.0 / 0.10)
    )
    segment = segment[["region", "partner_type", "partner", "segment_prior"]]
    data = data.merge(segment, on=["region", "partner_type", "partner"], how="left")
    prior_strength = 8.0
    smoothed_rate = (
        data["historical_bookings"] + prior_strength * data["segment_prior"]
    ) / (data["historical_opportunities"] + prior_strength)
    kepler_probability = 1.0 - np.power(
        1.0 - np.clip(smoothed_rate, 0.0, 0.95),
        data["future_opportunities"]
    )
    data["kepler_probability"] = np.clip(kepler_probability, 0.001, 0.995)

    features = [
        "region", "age_band", "travel_frequency", "spend_band",
        "loyalty_status", "partner_type", "partner",
        "historical_opportunities", "historical_bookings",
        "future_opportunities"
    ]
    data["bradley_probability"] = np.clip(
        model.predict_proba(data[features])[:, 1], 0.001, 0.995
    )
    return data


def make_xls(data: pd.DataFrame) -> bytes:
    """Create a real legacy .xls workbook in memory; no export file is saved."""
    import xlwt

    columns = [
        ("customer_id", "Customer ID"),
        ("region", "Region"),
        ("partner_type", "Partner type"),
        ("partner", "Partner"),
        ("probability_pct", "90-day booking probability (%)"),
        ("historical_bookings", "Historical bookings"),
        ("historical_opportunities", "Historical opportunities"),
    ]
    wb = xlwt.Workbook()
    ws = wb.add_sheet("Prospective Targets")
    header_style = xlwt.easyxf("font: bold on; pattern: pattern solid, fore_colour gray25;")
    for col_idx, (_, label) in enumerate(columns):
        ws.write(0, col_idx, label, header_style)
        ws.col(col_idx).width = 5000 if col_idx < 4 else 6500

    export = data.copy()
    export["probability_pct"] = (export["probability"] * 100).round(1)
    for row_idx, row in enumerate(export.to_dict("records"), start=1):
        for col_idx, (key, _) in enumerate(columns):
            value = row.get(key, "")
            ws.write(row_idx, col_idx, value if pd.notna(value) else "")
    output = BytesIO()
    wb.save(output)
    return output.getvalue()


st.set_page_config(page_title=APP_TITLE, page_icon="✈️", layout="wide")
st.title(APP_TITLE)
st.caption("Customer intelligence for partner growth")

customers, history, model = load_runtime_data()
scored = add_predictions(history, model)

with st.sidebar:
    st.header("Analysis controls")
    source = st.selectbox("Source", ["Kepler Research", "Bradley Associates"])
    region_options = ["All regions"] + REGIONS
    selected_region = st.selectbox("Travel region", region_options)
    partner_type = st.selectbox("Partner type", ["Airlines", "Hotels", "Restaurants"])
    partner_options = ["All partners"] + PARTNERS[partner_type]
    selected_partner = st.selectbox("Partner", partner_options)
    view = st.radio("View", ["Observed Usage", "Prospective Targets"])
    st.divider()
    if st.button("Reset choices", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    if st.button("Exit", use_container_width=True):
        st.info("You can close this browser tab or use your device's app switcher to exit.")

probability_column = (
    "kepler_probability" if source == "Kepler Research"
    else "bradley_probability"
)
filtered = scored.copy()
if selected_region != "All regions":
    filtered = filtered[filtered["region"] == selected_region]
filtered = filtered[filtered["partner_type"] == partner_type]
if selected_partner != "All partners":
    filtered = filtered[filtered["partner"] == selected_partner]

if view == "Observed Usage":
    st.subheader("Observed Usage")
    st.write("Historical customer activity, booking opportunities and partner usage.")
    observed = (
        filtered.groupby(["partner", "partner_type"], as_index=False)
        .agg(
            customers=("customer_id", "nunique"),
            historical_bookings=("historical_bookings", "sum"),
            booking_opportunities=("historical_opportunities", "sum"),
        )
    )
    observed["historical_booking_rate_pct"] = (
        100 * observed["historical_bookings"] /
        observed["booking_opportunities"].clip(lower=1)
    ).round(1)
    c1, c2, c3 = st.columns(3)
    c1.metric("Customers represented", f"{filtered['customer_id'].nunique():,}")
    c2.metric("Historical bookings", f"{int(filtered['historical_bookings'].sum()):,}")
    c3.metric("Booking opportunities", f"{int(filtered['historical_opportunities'].sum()):,}")
    st.dataframe(observed.sort_values("historical_bookings", ascending=False), use_container_width=True, hide_index=True)
    st.bar_chart(observed.set_index("partner")["historical_bookings"])
else:
    st.subheader("Prospective Targets")
    st.write(
        f"Customers ranked by their estimated probability of booking with the selected partner "
        f"during the next 90 days. Source: **{source}**."
    )
    targets = filtered.copy()
    targets["probability"] = targets[probability_column]
    if selected_partner == "All partners":
        st.info("Choose an individual partner to prepare a partner-specific customer export.")
    targets = targets.sort_values("probability", ascending=False)
    display = targets[[
        "customer_id", "region", "partner_type", "partner",
        "probability", "historical_bookings", "historical_opportunities"
    ]].copy()
    display["probability"] = (display["probability"] * 100).round(1).astype(str) + "%"
    st.metric("Prospective customer records", f"{len(targets):,}")
    st.dataframe(display.head(500), use_container_width=True, hide_index=True)
    if selected_partner != "All partners":
        export_data = targets[[
            "customer_id", "region", "partner_type", "partner",
            "historical_bookings", "historical_opportunities"
        ]].copy()
        export_data["probability"] = targets["probability"].to_numpy()
        xls_bytes = make_xls(export_data)
        st.download_button(
            "Download prospective customer list (XLS)",
            data=xls_bytes,
            file_name=f"JourneySpend_{selected_partner.replace(' ', '_')}_{source.replace(' ', '_')}.xls",
            mime="application/vnd.ms-excel",
            use_container_width=True,
        )

st.caption(
    "Probabilities are generated at runtime from a synthetic customer and booking-history population. "
    "They are illustrative model outputs, not actual customer or partner records."
)
def reset_choices():
    st.session_state["source"] = "Kepler Research"
    st.session_state["region"] = "All Regions"
    st.session_state["partner_type"] = "Airlines"
    st.session_state["partner"] = "All Partners"

st.button("Reset Choices", on_click=reset_choices)
