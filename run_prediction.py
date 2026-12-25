"""Read persisted dataset, run both agency prediction methods, save outputs.

Run from project directory: python run_prediction.py
Input: data/journey_spend_data.xlsx
Output: predictions/kepler_predictions.csv and bradley_predictions.csv
"""
from pathlib import Path
import pandas as pd
from algorithm_adapters import predict_with_kepler, predict_with_bradley


def main():
    root = Path(__file__).resolve().parent
    source = root / "data" / "journey_spend_data.xlsx"
    if not source.exists():
        raise FileNotFoundError(f"Dataset not found: {source}. Run python generate_dataset.py first.")
    data = pd.read_excel(source, sheet_name="customer_partner_history")
    out = root / "predictions"
    out.mkdir(exist_ok=True)
    kepler = predict_with_kepler(data)
    bradley = predict_with_bradley(data)
    kepler.to_csv(out / "kepler_predictions.csv", index=False)
    bradley.to_csv(out / "bradley_predictions.csv", index=False)
    kepler.to_excel(out / "kepler_predictions.xlsx", index=False)
    bradley.to_excel(out / "bradley_predictions.xlsx", index=False)
    print(f"Read {len(data):,} customer-partner rows from {source}")
    print(f"Saved Kepler and Bradley outputs to {out}")
    print("Bradley uses the simulated booking_in_next_90_days target; not real-world booking labels.")


if __name__ == "__main__":
    main()
