"""Serialized bundle dataclass for the UP MPLADS anomaly detection pipeline."""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler


@dataclass
class AnomalyModelBundle:
    """Serialized artifacts for reproducible anomaly scoring and surrogate explainability."""

    feature_columns: list[str]
    medians: dict[str, float]
    scaler: RobustScaler
    iforest: IsolationForest
    lof: LocalOutlierFactor
    surrogate: RandomForestRegressor
    surrogate_r2: float
    random_state: int
