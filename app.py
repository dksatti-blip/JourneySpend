from pathlib import Path
import pandas as pd
import streamlit as st
from prediction_service import run_predictions
from dashboard_views import render_dashboard
from export_service import make_xls
from algorithm_adapters import available_algorithms

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "journey_spend_data.xlsx"

st.set_page_config(page_title="JourneySpend", page_icon="✈️", layout="wide")
st.title("JourneySpend")
st.caption("Hypothetical customer-partner booking intelligence | 90-day prospective targets")

if not DATA_FILE.exists():
    st.error("Saved dataset is missing. From the project directory run: python generate_dataset.py")
    st.stop()

@st.cache_data

def load_dataset(path, modified_time):
    return pd.read_excel(path, sheet_name="customer_partner_history")

data = load_dataset(str(DATA_FILE), DATA_FILE.stat().st_mtime)

def reset_sidebar_choices():
    """Reset every sidebar widget to its explicit default selection."""
    st.session_state["agency"] = available_algorithms()[0]
    st.session_state["region"] = "All regions"
    st.session_state["category"] = "All categories"
    st.session_state["partner"] = "All partners"
    st.session_state["view"] = "Observed Usage"
    st.session_state.pop("journeyspend_exit", None)


with st.sidebar:
    st.header("JourneySpend Menu")
    menu_item = st.radio(
        "Navigate",
        ["Dashboard", "About JourneySpend"],
        key="main_menu",
    )

    if menu_item == "Dashboard":
        st.divider()
        algorithm_name = st.selectbox("Source", available_algorithms(), key="agency")
        regions = ["All regions"] + sorted(data["region"].dropna().astype(str).unique().tolist())
        region_filter = st.selectbox("Region", regions, key="region")
        categories = ["All categories"] + sorted(data["partner_category"].dropna().astype(str).unique().tolist())
        partner_type = st.selectbox("Partner category", categories, key="category")
        partner_options = data["partner_name"].dropna().astype(str).unique().tolist()
        if partner_type != "All categories":
            partner_options = data.loc[data["partner_category"] == partner_type, "partner_name"].dropna().astype(str).unique().tolist()
        partner_filter = st.selectbox("Partner", ["All partners"] + sorted(partner_options), key="partner")
        view = st.radio("Dashboard view", ["Observed Usage", "Prospective Targets"], key="view")
        st.caption("Choose a source, region, partner and dashboard view.")
        st.divider()
        st.button(
            "Reset Choices",
            on_click=reset_sidebar_choices,
            use_container_width=True,
        )

if menu_item == "About JourneySpend":
    st.title("About JourneySpend")
    st.subheader("Customer journey insights and spending potential")
    st.write(
        "JourneySpend is a customer intelligence dashboard designed to help "
        "businesses explore consumer usage patterns and identify potential "
        "future opportunities across selected regions and business partners."
    )

    st.markdown("### What JourneySpend helps you explore")
    st.markdown("""
- **Observed Usage:** Review historical customer-partner usage patterns.
- **Prospective Targets:** Explore customers estimated as potential future users
  of a selected airline, hotel, or restaurant partner over a 90-day horizon.
- **Regional Opportunities:** Filter insights by region and partner category.
- **Compare Research Sources:** View estimates generated using different
  analytical approaches.
- **Export Target Lists:** Download prospective customer information in an
  Excel-compatible file for further analysis.
""")

    st.markdown("### How to use the dashboard")
    st.markdown("""
1. Open **Dashboard** from the sidebar menu.
2. Choose a research source, region, partner category, and partner.
3. Select **Observed Usage** or **Prospective Targets**.
4. Review the results and download the prospective target list if needed.
""")
    st.info(
        "JourneySpend's current dataset and training labels are synthetic. "
        "The scores illustrate analytical methods and are not validated "
        "forecasts based on real consumer booking data."
    )
    st.caption("JourneySpend | Customer insights for business planning")
    st.stop()

try:
    with st.spinner(f"Calculating customer-partner estimates with {algorithm_name}…"):
        scored = run_predictions(data, algorithm_name)
        st.session_state["last_scored"] = scored
        st.session_state["last_method"] = algorithm_name
        st.session_state["last_dataset_time"] = DATA_FILE.stat().st_mtime
        # Persist selected prediction output for reuse / reproducibility.
        pred_dir = ROOT / "predictions"
        pred_dir.mkdir(exist_ok=True)
        if algorithm_name.startswith("Kepler"):
            scored.to_csv(pred_dir / "kepler_predictions.csv", index=False)
        elif algorithm_name.startswith("Bradley"):
            scored.to_csv(pred_dir / "bradley_predictions.csv", index=False)
except Exception as exc:
    st.error(f"Prediction failed: {exc}")
    st.stop()

result = scored.copy()
if region_filter != "All regions":
    result = result[result["region"].astype(str) == region_filter]
if partner_type != "All categories":
    result = result[result["partner_category"].astype(str) == partner_type]
if partner_filter != "All partners":
    result = result[result["partner_name"].astype(str) == partner_filter]

render_dashboard(result, view, algorithm_name)
if view == "Prospective Targets" and not result.empty:
    prospects = result.sort_values("probability", ascending=False)
    st.download_button(
        "Download prospective customer list (XLS)",
        data=make_xls(prospects),
        file_name=f"JourneySpend_{algorithm_name.replace(' ', '_')}_90day_prospects.xls",
        mime="application/vnd.ms-excel",
        use_container_width=True,
    )

st.caption("Dataset and Bradley training labels are synthetic. Scores demonstrate the selected methods; they are not calibrated forecasts from real booking data or actual agency models.")
