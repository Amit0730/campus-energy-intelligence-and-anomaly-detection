"""Local FAISS Semantic Retrieval-Augmented Generation (RAG) Knowledge Base."""

import json
from typing import Any, Dict, List
import faiss
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from backend.config import LEGACY_WEBAPP_DIR, ROOT_DIR
from backend.database import session_scope
from backend.db_models import Building, Equipment, Incident, MaintenanceTicket


class EnergyKnowledgeRAG:
    """Indexes campus docs, tariff specs, buildings, equipment, incidents, and policies in FAISS."""

    def __init__(self, dim: int = 96):
        self.dim = dim
        self.documents: List[Dict[str, Any]] = []
        self.vectorizer = TfidfVectorizer(stop_words="english", max_features=2048, ngram_range=(1, 2))
        self.svd: TruncatedSVD | None = None
        self.index: faiss.IndexFlatIP | None = None

    def _collect_documents(self) -> List[Dict[str, Any]]:
        docs: List[Dict[str, Any]] = [
            {
                "doc_id": "policy:safety_rules",
                "category": "policy",
                "title": "Operational Safety & Actuation Interlock Policy",
                "text": (
                    "Physical building equipment control is hard-disabled by default (physical_control_enabled=False). "
                    "NEXUS AI may analyze telemetry, generate reports, create maintenance inspection tickets, and run isolated simulations autonomously. "
                    "Any operational schedule change requires PolicyEngine verification, SafetyAgent sign-off, and human operator approval. "
                    "Emergency stop immediately halts new agent runs and cancels active tasks."
                ),
            },
            {
                "doc_id": "tariff:indian_tou",
                "category": "tariff",
                "title": "Campus Time-of-Use (ToU) Electricity Tariff & CMD Structure",
                "text": (
                    "Standard campus ToU slabs: Off-Peak (22:00-06:00) at 6.20 INR/kWh, Normal (06:00-17:00) at 8.50 INR/kWh, "
                    "Peak (17:00-22:00) at 11.40 INR/kWh. Contracted Maximum Demand (CMD) penalty is 350.0 INR per excess kVA per month. "
                    "Power factor below 0.85 triggers low power factor warnings and increases apparent demand (kVA = kW / PF)."
                ),
            },
            {
                "doc_id": "terminology:energy_metrics",
                "category": "terminology",
                "title": "Energy Management Definitions (EUI, PAR, CDH, CQR, IPMVP M&V)",
                "text": (
                    "EUI (Energy Use Intensity) is annual kWh per square meter (kWh/m2/yr). PAR is Peak-to-Average Ratio. "
                    "Cooling Degree Hours CDH = max(0, T_outdoor - 22.0 C). Heating Degree Hours HDH = max(0, 16.0 - T_outdoor). "
                    "Conformalized Quantile Regression (CQR) produces calibrated prediction intervals. "
                    "Savings verification distinguishes predicted, estimated, simulated, and verified metered savings under IPMVP counterfactual baselines."
                ),
            },
            {
                "doc_id": "models:nexus_suite",
                "category": "models",
                "title": "NEXUS Eight Specialized Energy Intelligence Models",
                "text": (
                    "1. NEXUS Forecast: Rolling 1h and strict midnight day-ahead demand forecasting (Persistence, Ridge, RF, LightGBM, XGBoost, LSTM, GRU, TFT, Quantile). "
                    "2. NEXUS Sentinel: Hybrid anomaly detection (Isolation Forest, robust per-building residuals, autoencoder, CUSUM change-point, adaptive thresholds). "
                    "3. NEXUS Diagnostic: Fault classification and probabilistic root-cause ranking with equipment dependency graphs and SHAP. "
                    "4. NEXUS Health: Equipment degradation trends and maintenance priority scoring. "
                    "5. NEXUS Optimizer: Deterministic LP/MILP microgrid and load dispatch via OR-Tools/SciPy HiGHS. "
                    "6. NEXUS Solar: Physical irradiance + thermal derating vs ML solar forecasting. "
                    "7. NEXUS Risk: Overload, CMD breach, degradation, and uncertainty risk scoring. "
                    "8. NEXUS Adaptive: PSI/KS drift detection and gated champion/challenger promotion."
                ),
            },
        ]

        # Include audit report excerpt if present
        audit_md = ROOT_DIR / "docs" / "AUDIT_REPORT.md"
        if audit_md.exists():
            docs.append({
                "doc_id": "doc:audit_report",
                "category": "documentation",
                "title": "Phase Zero Engineering Audit Report",
                "text": audit_md.read_text(encoding="utf8")[:3000],
            })

        # Buildings, Equipment, Incidents, Maintenance Tickets from DB
        with session_scope() as db:
            for b in db.query(Building).all():
                docs.append({
                    "doc_id": f"building:{b.building_id}",
                    "category": "building",
                    "title": f"{b.name} ({b.building_type})",
                    "text": (
                        f"Building {b.name} ({b.building_id}) in {b.zone_label}, meter {b.meter_id}, area {b.area_sqm} m2, "
                        f"connected load {b.connected_load_kw} kW, chiller {b.chiller_tons} TR, solar {b.rooftop_solar_kwp} kWp, "
                        f"CMD limit {b.cmd_limit_kva} kVA, ECBC target EUI {b.ecbc_target_eui}, hours {b.primary_hours}."
                    ),
                })
            for eq in db.query(Equipment).all():
                docs.append({
                    "doc_id": f"equipment:{eq.equipment_id}",
                    "category": "equipment",
                    "title": f"{eq.name} ({eq.category})",
                    "text": f"Equipment {eq.equipment_id} in {eq.building_id}, category {eq.category}, rated {eq.rated_kw} kW, health {eq.health_score}, status {eq.status}.",
                })
            for inc in db.query(Incident).order_by(Incident.detected_at.desc()).limit(30).all():
                docs.append({
                    "doc_id": f"incident:{inc.incident_id}",
                    "category": "incident",
                    "title": inc.title,
                    "text": f"Incident {inc.incident_id} at {inc.building_id} ({inc.state}, {inc.severity}): {inc.title}. Action: {inc.recommended_action}. Notes: {inc.resolution_notes}",
                })
            for tk in db.query(MaintenanceTicket).order_by(MaintenanceTicket.created_at.desc()).limit(20).all():
                docs.append({
                    "doc_id": f"ticket:{tk.ticket_id}",
                    "category": "maintenance",
                    "title": tk.title,
                    "text": f"Maintenance ticket {tk.ticket_id} on {tk.equipment_id} ({tk.building_id}), priority {tk.priority}, status {tk.status}: {tk.description}",
                })

        # Academic benchmarks summary
        metrics_json = LEGACY_WEBAPP_DIR / "data" / "metrics_summary.json"
        if metrics_json.exists():
            m = json.loads(metrics_json.read_text(encoding="utf8"))
            docs.append({
                "doc_id": "benchmark:academic_synthetic",
                "category": "model_docs",
                "title": "Preserved Academic 6-Model Benchmark",
                "text": f"Best preserved model: {m.get('best_model')}. Comparison: {json.dumps(m.get('model_comparison', [])[:3])}. Anomaly metrics: {json.dumps(m.get('anomaly_metrics', {}))}.",
            })
        return docs

    def build_index(self) -> int:
        self.documents = self._collect_documents()
        corpus = [f"{d['title']} {d['text']}" for d in self.documents]
        tfidf = self.vectorizer.fit_transform(corpus)
        n_comp = min(self.dim, tfidf.shape[0] - 1, tfidf.shape[1] - 1)
        if n_comp >= 2:
            self.svd = TruncatedSVD(n_components=n_comp, random_state=42)
            vecs = self.svd.fit_transform(tfidf).astype(np.float32)
        else:
            self.svd = None
            vecs = tfidf.toarray().astype(np.float32)
        faiss.normalize_L2(vecs)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(vecs)
        return len(self.documents)

    def retrieve(self, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        if self.index is None or not self.documents:
            self.build_index()
        assert self.index is not None
        q_tfidf = self.vectorizer.transform([query or "campus energy optimization"])
        q_vec = self.svd.transform(q_tfidf).astype(np.float32) if self.svd is not None else q_tfidf.toarray().astype(np.float32)
        faiss.normalize_L2(q_vec)
        k = min(top_k, len(self.documents))
        scores, idxs = self.index.search(q_vec, k)
        results = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx < 0:
                continue
            doc = self.documents[int(idx)]
            results.append(
                {
                    "doc_id": doc["doc_id"],
                    "category": doc["category"],
                    "title": doc["title"],
                    "snippet": doc["text"][:340],
                    "similarity_score": round(float(score), 4),
                }
            )
        return results
