"""Generate a reproducible hypothetical JourneySpend customer/partner dataset.

Run from the project directory:
    python generate_dataset.py

Output:
    data/journey_spend_data.xlsx
    data/customer_partner_history.csv

This dataset is fictional and intended for prototype/testing only. It contains
no real people or real booking records.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261225
CUSTOMER_COUNT = 1200
OBSERVED_START = pd.Timestamp("2024-01-01")
OBSERVED_END = pd.Timestamp("2026-11-30")

REGIONS = ["Africa", "North America", "South America", "Asia", "Europe", "Oceania", "Middle East"]
REGION_WEIGHTS = [0.08, 0.22, 0.10, 0.25, 0.20, 0.08, 0.07]
PARTNERS = [
    ("Airline", "AeroVista Airways", 900.0),
    ("Airline", "SkyBridge Airlines", 780.0),
    ("Airline", "NorthStar Air", 1050.0),
    ("Airline", "BlueWave Aviation", 620.0),
    ("Hotel", "Harborlight Hotels", 420.0),
    ("Hotel", "Summit Grand Resorts", 680.0),
    ("Hotel", "UrbanNest Stays", 260.0),
    ("Hotel", "Palm Court Collection", 510.0),
    ("Restaurant", "Cedar & Spice Dining", 85.0),
    ("Restaurant", "Metro Table Restaurants", 62.0),
    ("Restaurant", "Coastal Kitchen Group", 110.0),
    ("Restaurant", "Garden Fork Bistro", 48.0),
]


def main() -> None:
    rng = np.random.default_rng(SEED)
    project_dir = Path(__file__).resolve().parent
    data_dir = project_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    customers = pd.DataFrame({
        "customer_id": [f"JS{n:06d}" for n in range(1, CUSTOMER_COUNT + 1)],
        "region": rng.choice(REGIONS, size=CUSTOMER_COUNT, p=REGION_WEIGHTS),
        "customer_segment": rng.choice(["Value", "Standard", "Premium"], size=CUSTOMER_COUNT, p=[0.35, 0.45, 0.20]),
        "tenure_months": rng.integers(3, 73, size=CUSTOMER_COUNT),
    })
    partners = pd.DataFrame(PARTNERS, columns=["partner_category", "partner_name", "average_event_spend"])
    partners.insert(0, "partner_id", [f"P{n:03d}" for n in range(1, len(partners) + 1)])

    days_total = (OBSERVED_END - OBSERVED_START).days + 1
    history_rows = []
    for c in customers.itertuples(index=False):
        # A latent activity level creates variation in usage across customers.
        activity = rng.lognormal(mean=-0.15, sigma=0.75)
        for p in partners.itertuples(index=False):
            category_multiplier = {"Airline": 0.20, "Hotel": 0.30, "Restaurant": 1.25}[p.partner_category]
            segment_multiplier = {"Value": 0.75, "Standard": 1.0, "Premium": 1.35}[c.customer_segment]
            region_multiplier = {"Africa": 0.85, "North America": 1.1, "South America": 0.9,
                                 "Asia": 1.05, "Europe": 1.1, "Oceania": 0.95, "Middle East": 1.0}[c.region]
            expected_events = activity * category_multiplier * segment_multiplier * region_multiplier
            event_count = int(rng.poisson(expected_events))
            # Synthetic future outcome used as Bradley's supervised training label.
            # It is generated independently of the predictor code and is not a real booking.
            booking_probability_90d = 1.0 - np.exp(-expected_events / days_total * 90.0)
            booking_in_next_90_days = int(rng.binomial(1, booking_probability_90d))
            # Dates are generated only when there is observed usage.
            if event_count:
                event_offsets = np.sort(rng.integers(0, days_total, size=event_count))
                first_date = OBSERVED_START + pd.Timedelta(days=int(event_offsets[0]))
                last_date = OBSERVED_START + pd.Timedelta(days=int(event_offsets[-1]))
                days_since_last = (OBSERVED_END - last_date).days
                spend = float(np.round(rng.gamma(shape=max(event_count, 1), scale=p.average_event_spend), 2))
            else:
                first_date = pd.NaT
                last_date = pd.NaT
                days_since_last = days_total
                spend = 0.0
            history_rows.append({
                "customer_id": c.customer_id,
                "region": c.region,
                "customer_segment": c.customer_segment,
                "tenure_months": int(c.tenure_months),
                "partner_id": p.partner_id,
                "partner_category": p.partner_category,
                "partner_name": p.partner_name,
                "transaction_count": event_count,
                "booking_in_next_90_days": booking_in_next_90_days,
                "simulated_90d_booking_probability": round(float(booking_probability_90d), 6),
                "total_spend": spend,
                "first_transaction": first_date,
                "last_transaction": last_date,
                "observed_start": OBSERVED_START,
                "observed_end": OBSERVED_END,
                "observed_days": days_total,
                "days_since_last_transaction": days_since_last,
                "history_type": "synthetic historical usage",
            })

    history = pd.DataFrame(history_rows)
    output_xlsx = data_dir / "journey_spend_data.xlsx"
    output_csv = data_dir / "customer_partner_history.csv"
    with pd.ExcelWriter(output_xlsx, engine="openpyxl") as writer:
        history.to_excel(writer, sheet_name="customer_partner_history", index=False)
        customers.to_excel(writer, sheet_name="customers", index=False)
        partners.to_excel(writer, sheet_name="partners", index=False)
        pd.DataFrame({"Dataset notes": [
            "Entirely hypothetical synthetic data for JourneySpend prototype/testing.",
            f"Generated with fixed random seed {SEED}; rerunning recreates the same data.",
            f"Customers: {CUSTOMER_COUNT}; partners: {len(partners)}; customer-partner rows: {len(history)}.",
            f"Observed history period: {OBSERVED_START.date()} through {OBSERVED_END.date()}.",
            "No real identities or actual purchases are included. booking_in_next_90_days is a simulated label for the Bradley model, not a verified outcome.",
            "transaction_count and total_spend describe simulated historical usage by customer and partner.",
        ]}).to_excel(writer, sheet_name="dataset_notes", index=False)
    history.to_csv(output_csv, index=False)
    print(f"Dataset created: {output_xlsx}")
    print(f"CSV copy created: {output_csv}")
    print(f"Customers: {len(customers):,} | Partners: {len(partners):,} | History rows: {len(history):,}")


if __name__ == "__main__":
    main()
