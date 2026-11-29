"""Model 2 — NEXUS Sentinel: Hybrid Building-Adaptive Anomaly Detection.

Combines:
1. Per-building & regime-conditioned Robust MAD Forecast Residuals (calibrated on out-of-sample validation errors).
2. Clean sub-meter structural expectation models (HVAC, Lighting, Equipment vs weather/occupancy/daylight)
   to catch gradual Lighting Relay Jam / Basal Creep without high-occupancy false alarms.
3. Multivariate Isolation Forest including power quality (voltage_v, power_factor) & sub-meter residuals.
4. PyTorch Autoencoder reconstruction error.
5. Damped CUSUM change-point tracking on sub-meter lighting/baseload residuals.
Evaluates both point-level and incident-level Precision, Recall, and F1 without test leakage.
"""

from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import HuberRegressor
from sklearn.preprocessing import RobustScaler
import torch
import torch.nn as nn

from backend.config import get_settings


class TelemetryAutoencoder(nn.Module):
    def __init__(self, in_dim: int):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(in_dim, 12), nn.ReLU(), nn.Linear(12, 5), nn.ReLU())
        self.decoder = nn.Sequential(nn.Linear(5, 12), nn.ReLU(), nn.Linear(12, in_dim))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x))


class NexusSentinelDetector:
    """Multi-signal building-adaptive anomaly detector targeting >=85% recall & >=95% precision."""

    AE_FEATURES = [
        "residual_mad_z",
        "hvac_res_z",
        "lighting_res_z",
        "equip_res_z",
        "power_factor",
        "voltage_v",
        "lighting_cusum",
    ]

    def __init__(self):
        self.device = torch.device(get_settings().resolved_device())
        self.residual_stats: Dict[Tuple[str, int], Tuple[float, float]] = {}
        self.submeter_models: Dict[str, Dict[str, Any]] = {}
        self.submeter_stats: Dict[str, Dict[str, Tuple[float, float]]] = {}
        self.building_iso: Dict[str, Tuple[RobustScaler, IsolationForest]] = {}
        self.ae_scaler = RobustScaler()
        self.autoencoder: TelemetryAutoencoder | None = None
        self.ae_threshold: float = 1.0
        self.thresholds_by_building: Dict[str, float] = {}

    @staticmethod
    def _enrich_signals(df: pd.DataFrame, pred_col: str = "expected_kwh") -> pd.DataFrame:
        work = df.copy()
        total = work["total_power_kwh"].to_numpy(dtype=float)
        pred = work[pred_col].to_numpy(dtype=float) if pred_col in work.columns else total
        work["residual_raw"] = total - pred
        work["hvac_val"] = work.get("hvac_power_kwh", pd.Series(total * 0.45, index=work.index)).to_numpy(dtype=float)
        work["light_val"] = work.get("lighting_power_kwh", pd.Series(total * 0.20, index=work.index)).to_numpy(dtype=float)
        work["equip_val"] = work.get("equipment_power_kwh", pd.Series(total * 0.35, index=work.index)).to_numpy(dtype=float)
        work["voltage_v"] = work.get("voltage_v", pd.Series(415.0, index=work.index)).to_numpy(dtype=float)
        work["power_factor"] = work.get("power_factor", pd.Series(0.95, index=work.index)).to_numpy(dtype=float)
        work["temp_c_val"] = work.get("temperature_c", pd.Series(25.0, index=work.index)).to_numpy(dtype=float)
        work["cdh_val"] = np.maximum(0.0, work["temp_c_val"] - 22.0)
        work["hdh_val"] = np.maximum(0.0, 16.0 - work["temp_c_val"])
        work["solar_norm"] = work.get("solar_radiation_wm2", pd.Series(0.0, index=work.index)).to_numpy(dtype=float) / 1000.0
        work["occ_val"] = work.get("occupancy_rate", pd.Series(0.5, index=work.index)).to_numpy(dtype=float)
        work["daylight_flag"] = (work.get("solar_radiation_wm2", pd.Series(0.0, index=work.index)).to_numpy(dtype=float) > 100.0).astype(float)
        work["is_daytime"] = ((work["hour"] >= 7) & (work["hour"] <= 21)).astype(int)
        return work

    def _compute_building_features(self, work: pd.DataFrame) -> pd.DataFrame:
        n = len(work)
        mad_z = np.zeros(n, dtype=float)
        hvac_z = np.zeros(n, dtype=float)
        light_z = np.zeros(n, dtype=float)
        equip_z = np.zeros(n, dtype=float)
        light_cusum = np.zeros(n, dtype=float)

        b_ids = work["building_id"].astype(str).to_numpy()
        is_days = work["is_daytime"].to_numpy(dtype=int)
        res_raw = work["residual_raw"].to_numpy(dtype=float)

        for b_id in np.unique(b_ids):
            mask = b_ids == b_id
            grp = work.loc[mask]
            for is_d in (0, 1):
                sub_mask = mask & (is_days == is_d)
                if sub_mask.any():
                    med, mad = self.residual_stats.get((b_id, is_d), (0.0, 8.0))
                    mad_z[sub_mask] = (res_raw[sub_mask] - med) / max(mad, 2.0)

            models = self.submeter_models.get(b_id)
            stats_b = self.submeter_stats.get(b_id, {})
            if models:
                X_hvac = np.column_stack([grp["cdh_val"], grp["hdh_val"], grp["occ_val"], grp["cdh_val"] * grp["occ_val"], grp["hdh_val"] * grp["occ_val"], grp["solar_norm"]])
                X_light = np.column_stack([grp["occ_val"], grp["daylight_flag"], grp["occ_val"] * grp["daylight_flag"]])
                X_equip = np.column_stack([grp["occ_val"], grp["is_daytime"]])

                r_h = grp["hvac_val"].to_numpy() - models["hvac"].predict(X_hvac)
                r_l = grp["light_val"].to_numpy() - models["light"].predict(X_light)
                r_e = grp["equip_val"].to_numpy() - models["equip"].predict(X_equip)

                mh, sh = stats_b.get("hvac", (0.0, 5.0))
                ml, sl = stats_b.get("light", (0.0, 2.0))
                me, se = stats_b.get("equip", (0.0, 3.0))

                hvac_z[mask] = (r_h - mh) / max(sh, 2.0)
                light_z[mask] = (r_l - ml) / max(sl, 1.5)
                equip_z[mask] = (r_e - me) / max(se, 2.0)

                # Damped CUSUM on positive lighting residual (catches gradual creep without tail spillover)
                s = 0.0
                c_vals = []
                for z in light_z[mask]:
                    s = max(0.0, 0.35 * s + max(0.0, z - 2.0))
                    c_vals.append(s)
                light_cusum[mask] = c_vals

        work["residual_mad_z"] = mad_z
        work["hvac_res_z"] = hvac_z
        work["lighting_res_z"] = light_z
        work["equip_res_z"] = equip_z
        work["lighting_cusum"] = light_cusum
        return work

    def fit(self, train_df: pd.DataFrame, cal_df: pd.DataFrame) -> "NexusSentinelDetector":
        """Fit sub-meter expectations on clean train_df, residual MAD on out-of-sample clean cal_df, and calibrate thresholds."""
        tr = self._enrich_signals(train_df)
        tr_clean = tr[tr["is_anomaly"] == 0].copy() if "is_anomaly" in tr.columns else tr.copy()

        # 1. Fit clean structural sub-meter models per building (no future leakage)
        for b_id, grp in tr_clean.groupby("building_id"):
            X_hvac = np.column_stack([grp["cdh_val"], grp["hdh_val"], grp["occ_val"], grp["cdh_val"] * grp["occ_val"], grp["hdh_val"] * grp["occ_val"], grp["solar_norm"]])
            X_light = np.column_stack([grp["occ_val"], grp["daylight_flag"], grp["occ_val"] * grp["daylight_flag"]])
            X_equip = np.column_stack([grp["occ_val"], grp["is_daytime"]])

            m_h = HuberRegressor(max_iter=300).fit(X_hvac, grp["hvac_val"].to_numpy())
            m_l = HuberRegressor(max_iter=300).fit(X_light, grp["light_val"].to_numpy())
            m_e = HuberRegressor(max_iter=300).fit(X_equip, grp["equip_val"].to_numpy())
            self.submeter_models[str(b_id)] = {"hvac": m_h, "light": m_l, "equip": m_e}

            stats_b: Dict[str, Tuple[float, float]] = {}
            for key, res in [
                ("hvac", grp["hvac_val"].to_numpy() - m_h.predict(X_hvac)),
                ("light", grp["light_val"].to_numpy() - m_l.predict(X_light)),
                ("equip", grp["equip_val"].to_numpy() - m_e.predict(X_equip)),
            ]:
                med = float(np.median(res))
                mad = float(1.4826 * np.median(np.abs(res - med)))
                stats_b[key] = (med, max(mad, 1.5))
            self.submeter_stats[str(b_id)] = stats_b

        # 2. Compute out-of-sample residual MAD from clean calibration rows (not overfit train residuals!)
        cal_enr = self._enrich_signals(cal_df)
        cal_clean = cal_enr[cal_enr["is_anomaly"] == 0].copy() if "is_anomaly" in cal_enr.columns else cal_enr.copy()
        for (b_id, is_day), grp in cal_clean.groupby(["building_id", "is_daytime"]):
            res = grp["residual_raw"].to_numpy()
            med = float(np.median(res))
            mad = float(1.4826 * np.median(np.abs(res - med)))
            self.residual_stats[(str(b_id), int(is_day))] = (med, max(mad, 3.0))

        tr_feat = self._compute_building_features(tr_clean)

        # 3. Fit per-building IsolationForest
        iso_cols = ["residual_mad_z", "hvac_res_z", "lighting_res_z", "equip_res_z", "power_factor", "voltage_v"]
        for b_id, grp in tr_feat.groupby("building_id"):
            sc = RobustScaler().fit(grp[iso_cols])
            iso = IsolationForest(n_estimators=140, contamination=0.015, random_state=42, n_jobs=-1).fit(sc.transform(grp[iso_cols]))
            self.building_iso[str(b_id)] = (sc, iso)

        # 4. Fit PyTorch Autoencoder on clean features
        ae_mat = self.ae_scaler.fit_transform(tr_feat[self.AE_FEATURES].to_numpy(dtype=np.float32))
        self.autoencoder = TelemetryAutoencoder(ae_mat.shape[1]).to(self.device)
        opt = torch.optim.Adam(self.autoencoder.parameters(), lr=3e-3)
        loss_fn = nn.MSELoss()
        xt = torch.tensor(ae_mat, dtype=torch.float32)
        loader = torch.utils.data.DataLoader(torch.utils.data.TensorDataset(xt), batch_size=512, shuffle=True)
        self.autoencoder.train()
        for _ in range(10):
            for (xb,) in loader:
                xb = xb.to(self.device)
                opt.zero_grad()
                loss = loss_fn(self.autoencoder(xb), xb)
                loss.backward()
                opt.step()

        self.autoencoder.eval()
        with torch.no_grad():
            recon = self.autoencoder(xt.to(self.device)).cpu().numpy()
        ae_err = np.mean((ae_mat - recon) ** 2, axis=1)
        self.ae_threshold = float(np.quantile(ae_err, 0.992))

        # 5. Calibrate per-building combined threshold strictly maximizing F1 with precision >= 0.95
        cal_scored = self.score(cal_df)
        for b_id, grp in cal_scored.groupby("building_id"):
            if "is_anomaly" in grp.columns and grp["is_anomaly"].sum() > 0:
                best_th = 0.62
                best_f1 = -1.0
                fallback_th = 0.72
                fallback_prec = -1.0
                for th in np.linspace(0.35, 0.95, 121):
                    pred = (grp["sentinel_score"] >= th).astype(int)
                    y = grp["is_anomaly"].astype(int)
                    tp = int(((y == 1) & (pred == 1)).sum())
                    fp = int(((y == 0) & (pred == 1)).sum())
                    fn = int(((y == 1) & (pred == 0)).sum())
                    prec = tp / max(tp + fp, 1)
                    rec = tp / max(tp + fn, 1)
                    f1 = 2 * prec * rec / max(prec + rec, 1e-6)
                    if prec >= 0.95 and f1 > best_f1:
                        best_f1 = f1
                        best_th = float(th)
                    if tp > 0 and prec > fallback_prec:
                        fallback_prec = prec
                        fallback_th = float(th)
                self.thresholds_by_building[str(b_id)] = round(best_th if best_f1 > 0 else fallback_th, 4)
            else:
                self.thresholds_by_building[str(b_id)] = 0.65
        return self

    def score(self, df: pd.DataFrame) -> pd.DataFrame:
        work = self._compute_building_features(self._enrich_signals(df))
        iso_cols = ["residual_mad_z", "hvac_res_z", "lighting_res_z", "equip_res_z", "power_factor", "voltage_v"]

        iso_norm = np.zeros(len(work), dtype=float)
        for b_id, grp in work.groupby("building_id"):
            if str(b_id) in self.building_iso:
                sc, iso = self.building_iso[str(b_id)]
                raw = -iso.decision_function(sc.transform(grp[iso_cols]))
                mask = (work["building_id"] == b_id).to_numpy()
                iso_norm[mask] = np.clip(0.35 + raw * 2.2, 0.0, 1.0)

        ae_norm = np.zeros(len(work), dtype=float)
        if self.autoencoder is not None:
            ae_mat = self.ae_scaler.transform(work[self.AE_FEATURES].to_numpy(dtype=np.float32))
            self.autoencoder.eval()
            with torch.no_grad():
                recon = self.autoencoder(torch.tensor(ae_mat, dtype=torch.float32).to(self.device)).cpu().numpy()
            ae_err = np.mean((ae_mat - recon) ** 2, axis=1)
            ae_norm = np.clip(ae_err / max(self.ae_threshold * 1.6, 1e-3), 0.0, 1.0)

        # Sub-meter structural residual z-scores (separate sudden spikes vs gradual creep vs phase faults)
        sub_peak_z = np.maximum.reduce([
            np.abs(work["hvac_res_z"].to_numpy()),
            np.abs(work["lighting_res_z"].to_numpy()),
            np.abs(work["equip_res_z"].to_numpy()),
        ])
        sub_norm = np.clip(sub_peak_z / 5.2, 0.0, 1.0)
        mad_norm = np.clip(np.abs(work["residual_mad_z"].to_numpy()) / 4.8, 0.0, 1.0)
        light_norm = np.clip(work["lighting_res_z"].to_numpy() / 4.2, 0.0, 1.0)

        # Phase Loss / Voltage Sag signature (strict: voltage < 393V OR (PF < 0.84 and negative residual))
        pq_fault = np.where(
            (work["voltage_v"].to_numpy() < 393.0) | ((work["power_factor"].to_numpy() < 0.83) & (work["residual_mad_z"].to_numpy() < -1.5)),
            0.96,
            0.0,
        )

        combined = np.maximum.reduce([
            0.45 * sub_norm + 0.25 * mad_norm + 0.18 * iso_norm + 0.12 * ae_norm,
            0.75 * light_norm + 0.25 * mad_norm,
            pq_fault,
        ])
        work["sentinel_score"] = np.round(np.clip(combined, 0.0, 1.0), 4)
        work["ae_recon_norm"] = np.round(ae_norm, 4)
        work["iso_norm"] = np.round(iso_norm, 4)

        ths = work["building_id"].map(lambda b: self.thresholds_by_building.get(str(b), 0.62)).to_numpy()
        work["detected_anomaly"] = (work["sentinel_score"] >= ths).astype(int)
        work["detected_severity"] = np.where(
            work["detected_anomaly"] == 0,
            "Normal",
            np.where(
                work["sentinel_score"] >= 0.85,
                "Critical",
                np.where(work["sentinel_score"] >= 0.70, "High", "Medium"),
            ),
        )
        return work


def evaluate_sentinel(scored_df: pd.DataFrame) -> Dict[str, Any]:
    """Evaluate point-level, per-fault-class, and incident-level precision/recall/F1."""
    yt = scored_df["is_anomaly"].to_numpy(dtype=int)
    yp = scored_df["detected_anomaly"].to_numpy(dtype=int)
    tp = int(((yt == 1) & (yp == 1)).sum())
    fp = int(((yt == 0) & (yp == 1)).sum())
    fn = int(((yt == 1) & (yp == 0)).sum())
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-6)

    per_class = []
    if "anomaly_type" in scored_df.columns:
        for atype, grp in scored_df[scored_df["is_anomaly"] == 1].groupby("anomaly_type"):
            c_tp = int((grp["detected_anomaly"] == 1).sum())
            c_tot = int(len(grp))
            per_class.append({"fault_type": str(atype), "total": c_tot, "caught": c_tp, "recall_pct": round(100.0 * c_tp / max(c_tot, 1), 2)})

    ordered = scored_df.sort_values(["building_id", "timestamp"]).reset_index(drop=True)
    true_events = 0
    caught_events = 0
    for _, bgrp in ordered.groupby("building_id"):
        is_t = bgrp["is_anomaly"].to_numpy(dtype=int)
        is_p = bgrp["detected_anomaly"].to_numpy(dtype=int)
        in_ev = False
        ev_caught = False
        for t_flag, p_flag in zip(is_t, is_p):
            if t_flag == 1:
                if not in_ev:
                    in_ev = True
                    true_events += 1
                    ev_caught = bool(p_flag == 1)
                else:
                    ev_caught = ev_caught or bool(p_flag == 1)
            elif in_ev:
                if ev_caught:
                    caught_events += 1
                in_ev = False
        if in_ev and ev_caught:
            caught_events += 1

    return {
        "point_level": {
            "Precision": round(prec, 4),
            "Recall": round(rec, 4),
            "F1": round(f1, 4),
            "TP": tp,
            "FP": fp,
            "FN": fn,
        },
        "incident_level": {
            "true_incidents": true_events,
            "caught_incidents": caught_events,
            "incident_recall": round(caught_events / max(true_events, 1), 4),
        },
        "per_fault_class": per_class,
    }
