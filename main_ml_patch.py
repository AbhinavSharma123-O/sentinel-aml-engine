"""
main_ml_patch.py
═══════════════════════════════════════════════════════════
This file shows the EXACT code blocks to add/modify in main.py (RC4)
to wire the ML model into the scoring pipeline.

DO NOT run this file directly. Copy-paste the sections below
into the corresponding locations in main.py.
═══════════════════════════════════════════════════════════
"""

# ─────────────────────────────────────────────────────────
# PATCH 1: Add this import at the top of main.py
# (after existing imports)
# ─────────────────────────────────────────────────────────

from ml_scorer import score_entity, get_model_info


# ─────────────────────────────────────────────────────────
# PATCH 2: Add this new endpoint anywhere in main.py
# (e.g. after /api/v1/metrics)
# ─────────────────────────────────────────────────────────

from fastapi import FastAPI   # already imported — shown for context

app = FastAPI()  # already exists — shown for context

@app.get("/api/v1/model-info")
async def model_info():
    """Returns live model card — architecture, metrics, top features."""
    return get_model_info()


# ─────────────────────────────────────────────────────────
# PATCH 3: Replace the score_transaction endpoint body.
#
# Find this section in main.py:
#   @app.post("/api/v1/transactions/score")
#   async def score_transaction(txn: TransactionEvent):
#
# Replace the entire function body with the one below.
# (All existing logic is preserved — ML is ADDITIVE, not replacing)
# ─────────────────────────────────────────────────────────

import time, math   # already imported

async def score_transaction(txn):   # signature unchanged

    start = time.time()

    # ── Existing signal engines (unchanged) ──────────────
    v_score, v_detail, v_count, v_total, v_avg = get_velocity_score(txn.sender_id, txn.amount)
    sg = get_cached_graph_score(txn.sender_id)
    rg = get_cached_graph_score(txn.receiver_id)
    ag = sg if sg["score"] >= rg["score"] else rg
    g_score = ag["score"]

    # ── Rule-based risk (existing formula, unchanged) ────
    rule_risk = round((0.6 * g_score) + (0.4 * v_score), 2)

    # ── ML model scoring (NEW — additive layer) ─────────
    primary     = ag.get("primary_culprit") or {}
    bridge_list = ag.get("bridge_nodes", [])
    nodes       = ag.get("nodes", [])

    # Extract graph features for ML
    pii_links   = ag.get("total_suspicious_links", 0)
    betweenness = bridge_list[0]["score"] if bridge_list else 0.0
    node_degree = len(nodes)
    is_hub      = bool(primary)
    is_bridge   = len(bridge_list) > 0

    # Count distinct channels from recent Redis history (approximation)
    channel_diversity = float(len(set([txn.channel])))   # extend if you track channels in Redis
    unique_receivers  = max(node_degree / 2, 1.0)         # approximation from graph degree

    ml_result = score_entity(
        v_score      = v_score,
        v_count      = float(v_count),
        v_total      = float(v_total),
        v_avg        = float(v_avg),
        v_peak       = float(v_total),    # peak = max seen (use Redis vel_max if tracking)
        g_score      = float(g_score),
        betweenness  = float(betweenness),
        pii_links    = int(pii_links),
        node_degree  = int(node_degree),
        is_hub       = is_hub,
        is_bridge    = is_bridge,
        count_24h    = float(v_count * 10),  # approximation; use vel_24h Redis key directly
        unique_receivers   = float(unique_receivers),
        channel_diversity  = float(channel_diversity),
        pattern_count      = 0,              # computed below; passed as 0 first pass
        cross_border       = False,          # extend: flag if sender/receiver countries differ
    )

    # ── Fused risk score (rule-based + ML blend) ─────────
    if ml_result["model_active"] and ml_result["ml_risk_score"] is not None:
        ml_score  = ml_result["ml_risk_score"]
        # Weighted blend: 60% rule-based (explainable) + 40% ML (predictive)
        risk_score = round((0.60 * rule_risk) + (0.40 * ml_score), 2)
    else:
        risk_score = rule_risk   # pure rule-based fallback

    decision = "BLOCK" if risk_score >= 80 else "FLAG" if risk_score >= 50 else "ALLOW"

    # ── Pattern detection (unchanged) ────────────────────
    has_susp   = ag.get("total_suspicious_links", 0) > 0
    node_count = len(ag.get("nodes", []))
    patterns   = classify_pattern_v2(v_count, v_total, g_score, has_susp, node_count)
    severity   = compute_severity(risk_score, patterns)
    confidence = build_confidence(v_score, g_score, len(patterns))

    latency = round((time.time() - start) * 1000, 2)

    # ── Metrics ──────────────────────────────────────────
    redis_client.incr("metrics:total_txns")
    redis_client.incr(f"metrics:{decision.lower()}s")
    redis_client.incrbyfloat("metrics:total_latency", latency)

    payload = {
        "txn_id": txn.txn_id, "sender_id": txn.sender_id,
        "amount": txn.amount, "decision": decision,
        "risk_score": risk_score, "severity": severity,

        # ── NEW: ML intelligence block ────────────────
        "ml_intelligence": {
            "active":        ml_result["model_active"],
            "ml_score":      ml_result["ml_risk_score"],
            "ml_label":      ml_result["ml_label"],
            "ml_confidence": ml_result["ml_confidence"],
            "ml_decision":   ml_result["ml_decision"],
            "explanation":   ml_result["ml_explanation"],
            "rule_score":    rule_risk,
            "blend_weights": {"rule": 0.60, "ml": 0.40},
        },

        # ── Existing fields (unchanged) ───────────────
        "intelligence": {
            "patterns":        patterns,
            "confidence":      confidence,
            "primary_culprit": ag.get("primary_culprit"),
            "bridge_nodes":    ag.get("bridge_nodes", []),
            "ranked_paths":    ag.get("ranked_paths", []),
        },
        "audit_trail": {
            "velocity": {
                "score": v_score, "detail": v_detail,
                "count": v_count, "total_amount": round(v_total, 2),
                "avg_amount": round(v_avg, 2), "window_secs": 60,
            },
            "sender_graph":   sg,
            "receiver_graph": rg,
            "score_breakdown": {
                "velocity_contribution": round(0.4 * v_score, 2),
                "topology_contribution": round(0.6 * g_score, 2),
                "velocity_weight": "40%", "topology_weight": "60%",
            }
        },
        "metadata": {"latency_ms": latency, "channel": txn.channel}
    }

    await manager.broadcast(payload)
    return payload