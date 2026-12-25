"""Prediction routing for the independent JourneySpend prediction phase."""
from algorithm_adapters import predict_with_kepler, predict_with_bradley, predict_local_baseline


def run_predictions(dataset, algorithm_name):
    if algorithm_name.startswith("Kepler"):
        return predict_with_kepler(dataset)
    if algorithm_name.startswith("Bradley"):
        return predict_with_bradley(dataset)
    return predict_local_baseline(dataset)
