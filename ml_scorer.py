"""
ml_scorer.py — Sentinel AML ML Inference Module
Drop this file next to main.py. It is auto-imported by main.py RC4+.

Responsibilities:
  1. Load the trained model + model card on startup
  2. Build the feature vector from RC4's transaction payload
  3. Return prediction, calibrated probability, and per-feature explanation
  4. Gracefully degrade if model is not yet trained (rule-based fallback)
"""

import os, json, logging
import numpy as np

logger = logging.getLogger("sentinel.ml")

MODEL_PATH = os.path.join("core", "models", "sentinel_aml_model.pkl")
META_PATH  = os.path.join("core", "models", "sentinel_aml_meta.json")


# ── Lazy loader (loaded once on first call, not at import time) ───────────
_model     = None
_meta      = None
_threshold = 0.5   # fallback before meta loads

def _load_model():
    global _model, _meta, _threshold
    if _model is not None:
        return True
    try:
        import joblib
        _model     = joblib.load(MODEL_PATH)
        with open(META_PATH) as f:
            _meta  = json.load(f)
        _threshold = _meta["optimal_threshold"]
        logger.info(f"[ML] Model loaded — threshold={_threshold:.4f} | "
                    f"ROC-AUC={_meta['metrics']['holdout_roc_auc']:.4f}")
        return True
    except FileNotFoundError:
        logger.warning("[ML] Model not found. Run train_model.py first. "
                       "Falling back to rule-based scoring.")
        return False
    except Exception as e:
        logger.error(f"[ML] Load error: {e}")
        return False


def _build_feature_vector(
    v_score:     float,
    v_count:     float,
    v_total:     float,
    v_avg:       float,
    v_peak:      float,
    g_score:     float,
    betweenness: float,
    pii_links:   int,
    node_degree: int,
    is_hub:      bool,
    is_bridge:   bool,
    count_24h:   float,
    unique_receivers: float,
    channel_diversity: float,
    pattern_count: int,
    cross_border: bool,
) -> np.ndarray:
    """
    Constructs the exact 20-feature vector the model was trained on.
    Must match FEATURE_COLS in train_model.py precisely.
    """
    # Raw features (15)
    raw = [
        v_count,             # velocity_60s
        v_total,             # total_volume_60s
        v_avg,               # avg_amount_60s
        v_peak,              # peak_amount_60s
        betweenness,         # betweenness_score
        float(pii_links),    # suspicious_pii_links
        float(node_degree),  # node_degree
        float(is_hub),       # is_hub
        float(is_bridge),    # is_bridge
        g_score,             # graph_score
        count_24h,           # count_24h
        unique_receivers,    # unique_receivers
        channel_diversity,   # channel_diversity
        float(pattern_count),# pattern_count
        float(cross_border), # cross_border_flag
    ]

    # Derived features (5)
    peak_to_avg_ratio          = v_peak / (v_avg + 1)
    volume_per_receiver        = v_total / (unique_receivers + 1)
    pii_per_degree             = pii_links / (node_degree + 1)
    velocity_24h_ratio         = v_count / (count_24h + 1)
    graph_velocity_interaction = g_score * v_count / 100

    derived = [
        peak_to_avg_ratio,
        volume_per_receiver,
        pii_per_degree,
        velocity_24h_ratio,
        graph_velocity_interaction,
    ]

    return np.array(raw + derived, dtype=np.float32).reshape(1, -1)


def _build_explanation(feature_vector: np.ndarray) -> dict:
    """
    Manual feature contribution explanation (SHAP-equivalent).
    Uses pre-computed importance ranks from the model card.
    Returns top-3 risk drivers for this specific prediction.
    """
    if _meta is None:
        return {}

    importance  = _meta.get("feature_importance", [])
    feature_vals = feature_vector.flatten().tolist()
    names        = _meta["feature_names"]

    # Score each feature: importance × normalized value
    drivers = []
    for entry in importance[:10]:  # only top-10 by global importance
        fname = entry["feature"]
        if fname not in names:
            continue
        idx   = names.index(fname)
        val   = feature_vals[idx] if idx < len(feature_vals) else 0
        score = entry["importance"] * min(abs(val) / 100, 1.0)
        drivers.append({"feature": fname, "value": round(val, 4), "contribution": round(score, 5)})

    drivers.sort(key=lambda x: x["contribution"], reverse=True)
    return {"top_drivers": drivers[:3]}


def score_entity(
    v_score:     float  = 0.0,
    v_count:     float  = 0.0,
    v_total:     float  = 0.0,
    v_avg:       float  = 0.0,
    v_peak:      float  = 0.0,
    g_score:     float  = 0.0,
    betweenness: float  = 0.0,
    pii_links:   int    = 0,
    node_degree: int    = 1,
    is_hub:      bool   = False,
    is_bridge:   bool   = False,
    count_24h:   float  = 0.0,
    unique_receivers: float   = 1.0,
    channel_diversity: float  = 1.0,
    pattern_count: int  = 0,
    cross_border: bool  = False,
) -> dict:
    """
    Main inference function. Called from main.py per transaction.

    Returns:
        {
            "ml_risk_score":   0-100 float (calibrated probability × 100)
            "ml_decision":     "BLOCK" | "FLAG" | "ALLOW"
            "ml_confidence":   0-1 float
            "ml_label":        "AML" | "BENIGN"
            "ml_explanation":  top-3 feature drivers
            "model_active":    bool (False = rule-based fallback)
        }
    """
    if not _load_model():
        # Graceful degradation — rule-based fallback
        return {
            "ml_risk_score":  None,
            "ml_decision":    None,
            "ml_confidence":  None,
            "ml_label":       None,
            "ml_explanation": {},
            "model_active":   False,
        }

    fv    = _build_feature_vector(
        v_score, v_count, v_total, v_avg, v_peak,
        g_score, betweenness, pii_links, node_degree,
        is_hub, is_bridge, count_24h, unique_receivers,
        channel_diversity, pattern_count, cross_border
    )

    prob   = float(_model.predict_proba(fv)[0][1])   # calibrated P(AML)
    label  = "AML" if prob >= _threshold else "BENIGN"
    score  = round(prob * 100, 2)

    ml_decision = (
        "BLOCK" if prob >= max(_threshold, 0.85) else
        "FLAG"  if prob >= _threshold else
        "ALLOW"
    )

    explanation = _build_explanation(fv)

    return {
        "ml_risk_score":  score,
        "ml_decision":    ml_decision,
        "ml_confidence":  round(prob, 4),
        "ml_label":       label,
        "ml_explanation": explanation,
        "model_active":   True,
    }


def get_model_info() -> dict:
    """Returns model card info for the /api/v1/model-info endpoint."""
    if not _load_model() or _meta is None:
        return {"status": "offline", "message": "Run train_model.py first."}
    return {
        "status":          "active",
        "version":         _meta.get("version"),
        "architecture":    _meta.get("architecture"),
        "roc_auc":         _meta["metrics"]["holdout_roc_auc"],
        "avg_precision":   _meta["metrics"]["holdout_avg_prec"],
        "threshold":       _meta["optimal_threshold"],
        "n_features":      len(_meta["feature_names"]),
        "top_features":    _meta["feature_importance"][:5],
    }