from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile
import pandas as pd
import requests

UCI_ONLINE_RETAIL_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"

def fetch_source_data(url: str) -> pd.DataFrame:
    """Download CSV, Excel, or the included UCI Online Retail ZIP source."""
    response = requests.get(url, timeout=90)
    response.raise_for_status()
    payload = response.content
    content_type = response.headers.get("content-type", "").lower()

    if url.lower().endswith(".zip") or "zip" in content_type or payload[:2] == b"PK":
        with ZipFile(BytesIO(payload)) as zf:
            excel_names = [n for n in zf.namelist() if n.lower().endswith((".xlsx", ".xls"))]
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if excel_names:
                return pd.read_excel(BytesIO(zf.read(excel_names[0])))
            if csv_names:
                return pd.read_csv(BytesIO(zf.read(csv_names[0])))
            raise ValueError("ZIP archive contains no CSV or Excel data file.")

    if url.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(BytesIO(payload))
    return pd.read_csv(BytesIO(payload))

def prepare_customer_features(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalize available records into customer-level features; preserve source IDs only."""
    df = raw.copy()
    aliases = {str(c).strip().lower(): c for c in df.columns}
    customer_col = next((aliases[k] for k in ("customerid", "customer_id", "customer id", "client_id")
                         if k in aliases), None)
    if customer_col is None:
        raise ValueError("Source needs a customer/account identifier column to build customer-level records.")

    df = df[df[customer_col].notna()].copy()
    df["customer_id"] = df[customer_col].astype(str)

    country_col = next((aliases[k] for k in ("country", "region", "market")
                        if k in aliases), None)
    if country_col:
        df["source_geography"] = df[country_col].astype(str)
        df["region"] = df[country_col].map(country_to_region).fillna("Other")
    else:
        df["source_geography"] = "Unknown"
        df["region"] = "Other"

    date_col = next((aliases[k] for k in ("invoicedate", "invoice_date", "date", "transaction_date")
                     if k in aliases), None)
    if date_col:
        df["transaction_date"] = pd.to_datetime(df[date_col], errors="coerce")
    else:
        df["transaction_date"] = pd.NaT

    amount_col = next((aliases[k] for k in ("amount", "total", "sales", "revenue")
                       if k in aliases), None)
    if amount_col:
        df["transaction_amount"] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)
    elif "Quantity" in df.columns and "UnitPrice" in df.columns:
        df["transaction_amount"] = (
            pd.to_numeric(df["Quantity"], errors="coerce").fillna(0) *
            pd.to_numeric(df["UnitPrice"], errors="coerce").fillna(0)
        )
    else:
        df["transaction_amount"] = 0.0

    customer = df.groupby(["customer_id", "region", "source_geography"], as_index=False).agg(
        transaction_count=("customer_id", "size"),
        total_spend=("transaction_amount", "sum"),
        first_transaction=("transaction_date", "min"),
        last_transaction=("transaction_date", "max"),
    )
    customer["observed_days"] = (customer["last_transaction"] - customer["first_transaction"]).dt.days.clip(lower=1).fillna(365)
    customer["days_since_last_transaction"] = (customer["last_transaction"].max() - customer["last_transaction"]).dt.days.fillna(365).clip(lower=0)
    customer["partner_type"] = "Retail dataset category"
    customer["partner"] = "Source merchants (not travel partners)"
    customer["source_data_as_of"] = customer["last_transaction"].max()
    return customer

def country_to_region(country: str) -> str:
    c = country.strip().lower()
    asia = {"india", "china", "japan", "singapore", "hong kong", "malaysia", "thailand",
            "taiwan", "south korea", "united arab emirates", "saudi arabia"}
    europe = {"united kingdom", "france", "germany", "spain", "italy", "netherlands",
              "portugal", "sweden", "norway", "belgium", "switzerland", "eire", "austria"}
    north_america = {"united states", "usa", "canada", "mexico"}
    oceania = {"australia", "new zealand"}
    africa = {"south africa", "kenya", "egypt", "nigeria"}
    if c in asia: return "Asia"
    if c in europe: return "Europe"
    if c in north_america: return "North America"
    if c in oceania: return "Oceania"
    if c in africa: return "Africa"
    if "brazil" in c or "argentina" in c or "chile" in c: return "South America"
    return "Other"
