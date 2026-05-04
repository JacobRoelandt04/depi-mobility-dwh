import pandas as pd
import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing

class BlueBikeForecaster:
    def __init__(self, station_series):
        self.station_series = station_series
        self.tes_models = {}
        self.tes_fit_end = {}
        for name, s in station_series.items():
            contig = self._longest_contiguous(s)
            if len(contig) >= 14:
                try:
                    self.tes_models[name] = ExponentialSmoothing(
                        contig, seasonal_periods=7, trend='add', seasonal='add'
                    ).fit()
                    self.tes_fit_end[name] = contig.index.max()
                except Exception:
                    pass

    @staticmethod
    def _longest_contiguous(s):
        if len(s) == 0:
            return s
        d = s.index.to_series().diff().dt.days
        grp = (d != 1).cumsum()
        runs = list(s.groupby(grp))
        return max(runs, key=lambda kv: len(kv[1]))[1]

    def stations_available(self):
        return sorted(self.station_series.keys())

    def _naive(self, series, target_date):
        for w in [1, 2, 3]:
            ref = target_date - pd.Timedelta(days=7 * w)
            if ref in series.index:
                return series[ref]
        same = series[series.index.weekday == target_date.weekday()]
        return same.mean() if len(same) else 0

    def forecast(self, station_name, horizon):
        s = self.station_series.get(station_name)
        if s is None:
            raise ValueError(f"Station '{station_name}' niet gevonden.")
        last = s.index.max()
        dates = pd.date_range(last + pd.Timedelta(days=1), periods=horizon, freq="D")
        rows = []
        for d in dates:
            if station_name in self.tes_models:
                steps = (d - self.tes_fit_end[station_name]).days
                pred = float(self.tes_models[station_name].forecast(steps).iloc[-1])
            else:
                pred = float(self._naive(s, d))
            rows.append({"date": d, "predicted_rentals": max(0, round(pred))})
        return pd.DataFrame(rows)