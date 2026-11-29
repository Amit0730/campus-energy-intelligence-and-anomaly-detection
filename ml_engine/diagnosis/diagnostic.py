"""Model 3 — NEXUS Diagnostic: Multiclass Fault Classification + SHAP + Graph Evidence."""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.preprocessing import LabelEncoder
import xgboost as xgb


class NexusDiagnosticEngine:
    """Probabilistic fault classifier & evidence fusion with synthetic-label disclosure."""

    FAULT_FEATURES = [
        "total_power_kwh",
        "hvac_power_kwh",
        "lighting_power_kwh",
        "equipment_power_kwh",
        "temperature_c",
        "occupancy_rate",
        "hour",
        "is_weekend",
        "power_factor",
        "voltage_v",
    ]

    SYNTHETIC_LIMITATION = (
        "Diagnostic classifier is trained on labeled synthetic fault archetypes "
        "(Off-Hours HVAC Leakage, Heavy Equipment Overload, Power Phase Loss, Lighting Relay Jam / Basal Creep); "
        "field validation and SHAP != causation guardrails apply."
    )

    def __init__(self):
        self.label_encoder = LabelEncoder()
        self.xgb_clf = xgb.XGBClassifier(n_estimators=120, max_depth=5, learning_rate=0.07, random_state=42, tree_method="hist", verbosity=0)
        self.rf_clf = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1)
        self.explainer: shap.TreeExplainer | None = None
        self.metrics: Dict[str, Any] = {}

    def fit_and_evaluate(self, train_df: pd.DataFrame, test_df: pd.DataFrame) -> Dict[str, Any]:
        tr_anom = train_df[train_df["is_anomaly"] == 1].copy() if (train_df["is_anomaly"] == 1).sum() > 20 else train_df.copy()
        te_anom = test_df[test_df["is_anomaly"] == 1].copy() if (test_df["is_anomaly"] == 1).sum() > 10 else test_df.copy()

        cols = [c for c in self.FAULT_FEATURES if c in tr_anom.columns]
        self.FAULT_FEATURES = cols

        y_tr = self.label_encoder.fit_transform(tr_anom["anomaly_type"].astype(str))
        y_te = self.label_encoder.transform(te_anom["anomaly_type"].astype(str))

        self.xgb_clf.fit(tr_anom[cols], y_tr)
        self.rf_clf.fit(tr_anom[cols], y_tr)
        self.explainer = shap.TreeExplainer(self.xgb_clf)

        xgb_acc = float(accuracy_score(y_te, self.xgb_clf.predict(te_anom[cols])))
        rf_acc = float(accuracy_score(y_te, self.rf_clf.predict(te_anom[cols])))
        self.metrics = {
            "xgb_fault_accuracy": round(xgb_acc, 4),
            "rf_fault_accuracy": round(rf_acc, 4),
            "classes": list(self.label_encoder.classes_),
            "limitation_disclosure": self.SYNTHETIC_LIMITATION,
        }
        return self.metrics

    def diagnose(self, row: pd.Series) -> Dict[str, Any]:
        X_row = pd.DataFrame([{c: float(row.get(c, 0.0)) for c in self.FAULT_FEATURES}])
        probs_xgb = self.xgb_clf.predict_proba(X_row)[0]
        probs_rf = self.rf_clf.predict_proba(X_row)[0]
        probs = 0.55 * probs_xgb + 0.45 * probs_rf

        ranked: List[Dict[str, Any]] = []
        for cls_idx, prob in sorted(enumerate(probs), key=lambda x: x[1], reverse=True):
            ranked.append({
                "fault_class": str(self.label_encoder.inverse_transform([cls_idx])[0]),
                "probability": round(float(prob), 4),
            })

        top_shap = []
        if self.explainer is not None:
            sv = self.explainer.shap_values(X_row)
            top_cls = int(np.argmax(probs))
            if isinstance(sv, list):
                vec = sv[top_cls][0]
            elif sv.ndim == 3:
                vec = sv[0, :, top_cls]
            else:
                vec = sv[0]
            top_shap = [
                {"feature": feat, "shap_contribution": round(float(val), 4)}
                for feat, val in sorted(zip(self.FAULT_FEATURES, vec), key=lambda p: abs(p[1]), reverse=True)[:5]
            ]

        return {
            "ranked_diagnoses": ranked[:4],
            "shap_attributions": top_shap,
            "causal_warning": "SHAP feature attributions reflect predictive feature impact, not physical causal proof.",
            "synthetic_label_disclosure": self.SYNTHETIC_LIMITATION,
        }
