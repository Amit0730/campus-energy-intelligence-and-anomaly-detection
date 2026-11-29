"""Risk Score Weight Sensitivity Analysis Engine."""

from typing import Dict, List, Optional
import numpy as np
import pandas as pd

DEFAULT_WEIGHTS: Dict[str, float] = {
    "anomaly_rate": 0.40,
    "peak_exceedance": 0.35,
    "baseload_ratio": 0.25,
}

LABEL_STABLE = "Stable"
LABEL_MODERATE = "Moderate"
LABEL_SENSITIVE = "Sensitive"


def get_stability_label(rank_range: int) -> str:
    """Classify rank volatility over weight perturbations."""
    if rank_range <= 1:
        return LABEL_STABLE
    if rank_range <= 3:
        return LABEL_MODERATE
    return LABEL_SENSITIVE


def renormalize_weights(weights: Dict[str, float], target_key: str, factor: float) -> Dict[str, float]:
    """Scale one component weight by factor and renormalize all weights to sum to 1.0."""
    scaled = {k: max(0.0, float(v) * (float(factor) if k == target_key else 1.0)) for k, v in weights.items()}
    total = sum(scaled.values())
    if total <= 0:
        n = len(scaled)
        return {k: 1.0 / n for k in scaled}
    return {k: v / total for k, v in scaled.items()}


def generate_weight_variations(
    base_weights: Dict[str, float],
    factors: Optional[List[float]] = None,
) -> List[Dict[str, float]]:
    """Generate one-at-a-time multiplicative weight perturbation scenarios."""
    if factors is None:
        factors = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
    variations = [dict(base_weights)]
    for key in base_weights:
        for factor in factors:
            variations.append(renormalize_weights(base_weights, key, factor))
    return variations


def compute_building_scores(df: pd.DataFrame, weights: Dict[str, float]) -> pd.DataFrame:
    """Compute weighted scores and deterministic ranks (1 = highest risk)."""
    score = np.zeros(len(df), dtype=float)
    for col, w in weights.items():
        if col in df.columns:
            score += df[col].to_numpy(dtype=float) * float(w)
    out = pd.DataFrame({"building": df["building"].values, "score": np.round(score, 8)})
    out["rank"] = out["score"].rank(ascending=False, method="min").astype(int)
    return out


def analyze_risk_sensitivity(
    df: pd.DataFrame,
    base_weights: Optional[Dict[str, float]] = None,
) -> Dict[str, object]:
    """Evaluate building rank stability across weight variations."""
    if df is None or df.empty:
        raise ValueError("Input components DataFrame is empty")
    if "building" not in df.columns:
        raise ValueError("Building column 'building' not found")

    weights = dict(base_weights) if base_weights is not None else dict(DEFAULT_WEIGHTS)
    baseline = compute_building_scores(df, weights).set_index("building")
    variations = generate_weight_variations(weights)

    rank_matrix = []
    for var_w in variations:
        scored = compute_building_scores(df, var_w).set_index("building")
        rank_matrix.append(scored["rank"])
    ranks_df = pd.concat(rank_matrix, axis=1)

    rows = []
    for b in baseline.index:
        b_rank = int(baseline.loc[b, "rank"])
        best_r = int(ranks_df.loc[b].min())
        worst_r = int(ranks_df.loc[b].max())
        r_range = worst_r - best_r
        rows.append(
            {
                "building": b,
                "baseline_score": round(float(baseline.loc[b, "score"]), 3),
                "baseline_rank": b_rank,
                "best_rank": best_r,
                "worst_rank": worst_r,
                "rank_range": r_range,
                "stability_label": get_stability_label(r_range),
            }
        )
    summary_table = pd.DataFrame(rows).sort_values("baseline_rank").reset_index(drop=True)
    return {"summary_table": summary_table, "variations_count": len(variations)}
