from __future__ import annotations

from typing import Dict
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from network_data import STOPS_CATALOG, generate_historical_training_data


class DemandForecaster:
    """
    100% offline scikit-learn demand forecaster trained on historical BMTC
    stop/hour/weather profiles. Combines GPS dwell (>40s), full ETM load (60/60),
    and ML expected arrivals to estimate unserved queues without stop cameras.
    """

    def __init__(self, seed: int = 42) -> None:
        self.stop_idx_map: Dict[str, int] = {
            sid: idx for idx, sid in enumerate(STOPS_CATALOG.keys())
        }
        self.model = RandomForestRegressor(
            n_estimators=40,
            max_depth=8,
            random_state=seed,
            n_jobs=1,
        )
        self._fit_offline_model(seed=seed)

    def _fit_offline_model(self, seed: int) -> None:
        df = generate_historical_training_data(seed=seed, days=21)
        feature_cols = [
            "stop_idx",
            "is_hub",
            "base_demand",
            "hour",
            "is_weekend",
            "is_rain",
        ]
        self.model.fit(df[feature_cols], df["arrivals_per_min"])

    def predict_stop_arrivals_per_min(
        self,
        stop_id: str,
        hour: int,
        is_rain: bool = False,
        is_weekend: bool = False,
    ) -> float:
        stop = STOPS_CATALOG[stop_id]
        row = pd.DataFrame(
            [
                {
                    "stop_idx": float(self.stop_idx_map[stop_id]),
                    "is_hub": 1.0 if stop.is_hub else 0.0,
                    "base_demand": float(stop.base_arrivals_per_min),
                    "hour": float(hour),
                    "is_weekend": 1.0 if is_weekend else 0.0,
                    "is_rain": 1.0 if is_rain else 0.0,
                }
            ]
        )
        pred = float(self.model.predict(row)[0])
        return max(0.3, round(pred, 2))

    @staticmethod
    def infer_etm_and_left_behind(
        expected_arrivals_window: float,
        observed_boardings: int,
        available_seats: int,
        dwell_sec: float,
        reported_crowded: bool,
        paid_tickets: int,
        zero_value_shakti_tickets: int,
        pass_taps: int,
        capacity: int = 60,
    ) -> Dict[str, object]:
        total_etm = paid_tickets + zero_value_shakti_tickets + pass_taps
        true_occupancy = total_etm / max(1, capacity)

        verified_spare_capacity = bool(reported_crowded and true_occupancy < 0.45)
        etm_sync_warning = bool(
            dwell_sec > 35.0 and observed_boardings == 0 and true_occupancy < 0.70
        )

        dwell_anomaly_40s = dwell_sec > 40.0
        residual = max(0.0, expected_arrivals_window - float(observed_boardings))

        if available_seats == 0 and not etm_sync_warning:
            inferred_left_behind = int(round(residual + (2.0 if dwell_anomaly_40s else 0.0)))
        elif dwell_anomaly_40s and not etm_sync_warning:
            inferred_left_behind = int(round(residual * 0.65))
        else:
            inferred_left_behind = 0

        return {
            "true_occupancy": round(true_occupancy, 3),
            "verified_spare_capacity": verified_spare_capacity,
            "etm_sync_warning": etm_sync_warning,
            "dwell_anomaly_40s": dwell_anomaly_40s,
            "inferred_left_behind": max(0, inferred_left_behind),
        }
