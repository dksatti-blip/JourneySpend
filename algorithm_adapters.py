"""JourneySpend prediction methods for synthetic customer-partner booking data.

Kepler: smoothed historical booking rates converted to 90-day booking probability.
Bradley: Gradient-Boosted Decision Trees trained on a simulated 90-day booking label.
These are prototype methods, not proprietary models of the hypothetical agencies.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

HORIZON_DAYS = 90


def _num(df: pd.DataFrame, col: str, default=0.0) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce").fillna(default) if col in df else pd.Series(default, index=df.index, dtype=float)


def predict_with_kepler(data: pd.DataFrame) -> pd.DataFrame:
    """Estimate P(>=1 booking in next 90 days) using smoothed historical rates.

    Rate = (observed bookings + prior rate * prior exposure) /
           (observed days + prior exposure). Prior rate is from the region and
    partner category cohort, with global category and overall fallbacks.
    Poisson conversion: P(>=1 booking in 90d) = 1 - exp(-rate * 90).
    """
    result = data.copy()
    bookings = _num(result, "transaction_count").clip(lower=0)
    observed_days = _num(result, "observed_days", 365).clip(lower=1)
    category = result.get("partner_category", pd.Series("Other", index=result.index)).astype(str)
    region = result.get("region", pd.Series("All", index=result.index)).astype(str)

    global_rate = bookings.sum() / max(observed_days.sum(), 1)
    category_key = category
    cat_bookings = bookings.groupby(category_key).transform("sum")
    cat_days = observed_days.groupby(category_key).transform("sum")
    category_rate = (cat_bookings / cat_days.replace(0, np.nan)).fillna(global_rate)

    cohort_key = region + "|" + category
    cohort_bookings = bookings.groupby(cohort_key).transform("sum")
    cohort_days = observed_days.groupby(cohort_key).transform("sum")
    cohort_rate = (cohort_bookings / cohort_days.replace(0, np.nan)).fillna(category_rate)

    # 180-day prior exposure stabilizes sparse customer/partner histories.
    prior_rate = 0.70 * cohort_rate + 0.30 * category_rate
    smoothed_rate = (bookings + prior_rate * 180.0) / (observed_days + 180.0)
    probability = 1.0 - np.exp(-smoothed_rate * HORIZON_DAYS)
    result["probability"] = probability.clip(0, 1)
    result["prediction_label"] = "Estimated probability of >=1 booking with partner in next 90 days"
    result["model_method"] = "Kepler: smoothed historical booking rates"
    result["model_notes"] = "Historical counts smoothed with region/partner-category cohort and category priors; Poisson 90-day conversion."
    return result


def _bradley_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build raw model inputs; categorical encoding is handled by the pipeline.

    Keeping categorical values as strings here is intentional. The pipeline's
    OneHotEncoder learns categories from training data and safely handles new
    categories at scoring time with handle_unknown="ignore".
    """
    features = pd.DataFrame(index=df.index)
    for col, default in [("transaction_count", 0), ("total_spend", 0),
                         ("days_since_last_transaction", 365), ("observed_days", 365),
                         ("tenure_months", 0), ("average_event_spend", 0)]:
        features[col] = _num(df, col, default).clip(lower=0)
    for col in ["region", "customer_segment", "partner_category", "partner_name"]:
        if col in df:
            features[col] = df[col].fillna("Unknown").astype(str)
    return features


def _bradley_model() -> Pipeline:
    """Categorical-safe Gradient Boosted Decision Tree model."""
    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", "passthrough", make_column_selector(dtype_include=np.number)),
            ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
             make_column_selector(dtype_include=object)),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    return Pipeline([
        ("preprocess", preprocess),
        ("classifier", HistGradientBoostingClassifier(
            max_iter=120, learning_rate=0.08, max_leaf_nodes=15,
            l2_regularization=1.0, random_state=42
        )),
    ])

def predict_with_bradley(data: pd.DataFrame) -> pd.DataFrame:
    """Train Gradient-Boosted Decision Trees to estimate 90-day booking likelihood.

    Requires generator-supplied synthetic target booking_in_next_90_days. It is
    excluded from model features. If absent, fail clearly instead of substituting
    a different target and claiming it is a 90-day booking probability.
    """
    result = data.copy()
    target_col = "booking_in_next_90_days"
    if target_col not in result:
        raise ValueError("Bradley requires booking_in_next_90_days in the generated dataset. Run python generate_dataset.py to regenerate it.")
    y = pd.to_numeric(result[target_col], errors="coerce").fillna(0).astype(int).clip(0, 1)
    if y.nunique() < 2:
        raise ValueError("Bradley training target has only one class; regenerate or expand the synthetic dataset.")

    X = _bradley_features(result)
    # Holdout Brier score for a basic quality diagnostic, then fit the final
    # model on all generated examples and score every customer-partner row.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )
    evaluation_model = _bradley_model()
    evaluation_model.fit(X_train, y_train)
    holdout_brier = float(brier_score_loss(y_test, evaluation_model.predict_proba(X_test)[:, 1]))

    model = _bradley_model()
    model.fit(X, y)
    result["probability"] = model.predict_proba(X)[:, list(model.classes_).index(1)].clip(0, 1)
    result["prediction_label"] = "Estimated probability of >=1 booking with partner in next 90 days"
    result["model_method"] = "Bradley: Gradient-Boosted Decision Trees (HistGradientBoostingClassifier)"
    result["model_notes"] = f"Trained on generated 90-day booking outcome label; 20% stratified holdout Brier score={holdout_brier:.4f}. Synthetic data only."
    result["holdout_brier_score"] = holdout_brier
    return result


def predict_local_baseline(data: pd.DataFrame) -> pd.DataFrame:
    """Legacy optional relative-activity score; not a booking probability."""
    result = data.copy()
    count = _num(result, "transaction_count")
    spend = _num(result, "total_spend")
    result["probability"] = (count.rank(pct=True) * .65 + spend.rank(pct=True) * .35).fillna(0).clip(0, 1)
    result["prediction_label"] = "Relative activity score—not booking probability"
    result["model_method"] = "Local baseline"
    result["model_notes"] = "Optional comparison score only; not one of the two agency methods."
    return result


def available_algorithms():
    return ["Kepler Research", "Bradley Associates"]
