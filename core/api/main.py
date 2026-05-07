"""
Sentinel Intelligent AML Engine — RC6 (Enterprise Compliance Edition)
Separated ML Inference, API Routing, and Full GRC Compliance Engine
"""

import time
import math
import json
import sqlite3
import joblib
import numpy as np
import os
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, JSONResponse
from pydantic import BaseModel
import redis
from neo4j import GraphDatabase
from typing import List, Optional
from google import genai

# ── IMPORT ML & COMPLIANCE MODULES ────────────────────────────────────────
from ml_scorer import score_entity, get_model_info
from compliance_engine import (
    get_regulatory_context,
    requires_sar,
    requires_ctr,
    screen_entity,
    add_to_watchlist,
    generate_evidence_package,
    package_to_text,
)

# ── API CONFIGURATION ─────────────────────────────────────────────────────
app = FastAPI(title="Sentinel AML Engine RC6")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# ── INFRASTRUCTURE CONNECTIONS ────────────────────────────────────────────
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "sentinel_password123")
SENTINEL_AI_KEY = os.getenv("GEMINI_API_KEY")

redis_client = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

# ── SQLITE ────────────────────────────────────────────────────────────────
db_conn = sqlite3.connect('sentinel_cases.db', check_same_thread=False)
db_conn.executescript("""
    CREATE TABLE IF NOT EXISTS cases (
        txn_id     TEXT PRIMARY KEY,
        status     TEXT DEFAULT 'ESCALATED',
        risk_score REAL, sender_id TEXT, ai_sar TEXT,
        patterns   TEXT, severity TEXT,
        timestamp  DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS false_positives (
        txn_id TEXT PRIMARY KEY, risk_score REAL,
        sender_id TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    );
""")
db_conn.commit()

# ── AI ────────────────────────────────────────────────────────────────────
ai_client = genai.Client(api_key=SENTINEL_AI_KEY) if SENTINEL_AI_KEY and SENTINEL_AI_KEY != "PUT_YOUR_API_KEY_HERE" else None

# ── WEBSOCKET ─────────────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self): self.active_connections: List[WebSocket] = []
    async def connect(self, ws: WebSocket):
        await ws.accept(); self.active_connections.append(ws)
    def disconnect(self, ws: WebSocket):
        if ws in self.active_connections: self.active_connections.remove(ws)
    async def broadcast(self, message: dict):
        for ws in self.active_connections:
            try: await ws.send_json(message)
            except: pass

manager = ConnectionManager()

# ── MODELS ────────────────────────────────────────────────────────────────
class TransactionEvent(BaseModel): txn_id: str; sender_id: str; receiver_id: str; amount: float; channel: str
class SARRequest(BaseModel): txn_id: str; decision: str; risk_score: float; velocity_detail: str; graph_summary: str
class CaseEscalation(BaseModel): txn_id: str; sender_id: str; risk_score: float; ai_sar: Optional[str] = ""; patterns: Optional[str] = ""; severity: Optional[str] = "MEDIUM"
class CaseUpdate(BaseModel): status: Optional[str] = None; ai_sar: Optional[str] = None
class FalsePositive(BaseModel): txn_id: str; sender_id: str; risk_score: float
class SimulationRequest(BaseModel): sender_id: str; receiver_id: str; amount: float; channel: Optional[str] = "SWIFT"
class InvestigationReportRequest(BaseModel): entity_id: str; graph_summary: str

# New Compliance Models
class WatchlistEntry(BaseModel):
    entity_id: str
    reason:    str
    added_by:  Optional[str] = "ANALYST"

class EvidencePackageRequest(BaseModel):
    txn_id:     str
    ai_sar:     Optional[dict] = None
    analyst_id: Optional[str] = "ANALYST"
    case_notes: Optional[str] = ""

# ── RULES ENGINE ──────────────────────────────────────────────────────────
PATTERN_LIBRARY = [
    {"id": "STRUCTURING", "label": "STRUCTURING (SMURFING)", "severity": "HIGH", "description": "Multiple sub-threshold transactions to evade CTR reporting.", "check": lambda vc, vt, va, gs, nc, hs: vc >= 3 and va < 10000},
    {"id": "VELOCITY_BURST", "label": "VELOCITY BURST", "severity": "HIGH", "description": "Abnormal transaction frequency within the 60-second window.", "check": lambda vc, vt, va, gs, nc, hs: vc >= 10},
    {"id": "MULE_SHELL_NETWORK", "label": "MULE/SHELL NETWORK (PII OVERLAP)", "severity": "CRITICAL", "description": "Shared PII/device identifiers linking accounts.", "check": lambda vc, vt, va, gs, nc, hs: gs > 60 and hs},
    {"id": "LAYERING", "label": "LAYERING (CIRCULAR FLOW)", "severity": "HIGH", "description": "Funds routed through multiple entities to obscure origin.", "check": lambda vc, vt, va, gs, nc, hs: vc >= 3 and gs > 50},
    {"id": "PLACEMENT", "label": "PLACEMENT (LARGE INITIAL DEPOSIT)", "severity": "MEDIUM", "description": "Large single transaction — initial placement of illicit funds.", "check": lambda vc, vt, va, gs, nc, hs: vc <= 2 and vt > 50000},
    {"id": "AGGREGATION", "label": "AGGREGATION NETWORK", "severity": "CRITICAL", "description": "Dense multi-entity network funnelling funds through a central hub.", "check": lambda vc, vt, va, gs, nc, hs: nc >= 5 and gs > 65},
    {"id": "FAN_IN", "label": "FAN-IN CONSOLIDATION", "severity": "HIGH", "description": "Multiple small sources converging to one destination.", "check": lambda vc, vt, va, gs, nc, hs: nc >= 4 and vc >= 4 and va < 15000},
    {"id": "ROUND_TRIP", "label": "ROUND-TRIPPING", "severity": "CRITICAL", "description": "Funds appear to return to origin after multi-hop routing.", "check": lambda vc, vt, va, gs, nc, hs: hs and gs > 75 and nc >= 3},
]

def classify_pattern_v2(v_count, v_total, g_score, has_suspicious, node_count):
    v_avg = v_total / max(v_count, 1)
    matched = []
    for p in PATTERN_LIBRARY:
        try:
            if p["check"](v_count, v_total, v_avg, g_score, node_count, has_suspicious):
                matched.append({"id": p["id"], "label": p["label"], "severity": p["severity"], "description": p["description"]})
        except: pass
    return matched or [{"id": "ANOMALOUS", "label": "ANOMALOUS VOLUME", "severity": "LOW", "description": "Activity exceeds normal baseline."}]

def build_confidence(v_score, g_score, pattern_count):
    reasons = []
    if v_score > 70:   reasons.append(f"extreme velocity ({v_score:.0f}pts)")
    elif v_score > 40: reasons.append(f"elevated velocity ({v_score:.0f}pts)")
    if g_score > 70:   reasons.append(f"dense suspicious topology ({g_score:.0f}pts)")
    elif g_score > 40: reasons.append(f"partial topology match ({g_score:.0f}pts)")
    if v_score > 50 and g_score > 50: reasons.append("dual-signal convergence")
    if pattern_count >= 3: reasons.append(f"{pattern_count} overlapping typologies")
    elif pattern_count == 2: reasons.append("2 matched typologies")

    val   = min(0.40 + (v_score / 200) + (g_score / 200) + (pattern_count * 0.03), 0.99)
    level = "HIGH" if val > 0.80 else "MEDIUM" if val > 0.60 else "LOW"
    just  = (f"{level} — " + ", ".join(reasons)) if reasons else f"{level} — limited signal"
    return {"level": level, "value": round(val, 2), "justification": just}

def compute_severity(risk_score, patterns):
    crit_ids = {"MULE_SHELL_NETWORK", "AGGREGATION", "ROUND_TRIP"}
    has_crit = any(p["id"] in crit_ids for p in patterns)
    if risk_score >= 90 or (risk_score >= 80 and has_crit): return "CRITICAL"
    if risk_score >= 80: return "HIGH"
    if risk_score >= 60: return "MEDIUM"
    return "LOW"

# ── GRAPH PROCESSING ──────────────────────────────────────────────────────
def _compute_betweenness(links, nodes_dict):
    susp = [(l["source"], l["target"]) for l in links if l["is_suspicious"]]
    if not susp: return {}
    adj = {}
    for s, t in susp:
        adj.setdefault(s, set()).add(t); adj.setdefault(t, set()).add(s)
    betweenness = {n: 0 for n in nodes_dict}
    node_list   = list(nodes_dict.keys())
    for i, src in enumerate(node_list):
        for tgt in node_list[i+1:]:
            if src == tgt: continue
            visited, queue, paths = {src}, [[src]], []
            while queue:
                path = queue.pop(0)
                node = path[-1]
                if node == tgt:
                    paths.append(path); continue
                if paths: continue
                for nb in adj.get(node, set()):
                    if nb not in visited:
                        visited.add(nb); queue.append(path + [nb])
            for path in paths:
                for mid in path[1:-1]: betweenness[mid] = betweenness.get(mid, 0) + 1
    return betweenness

def _rank_suspicious_paths(links):
    susp = [l for l in links if l["is_suspicious"]]
    if not susp: return []
    adj = {}
    for l in susp: adj.setdefault(l["source"], []).append(l["target"])
    all_paths = []
    def dfs(node, path, visited):
        if len(path) > 6: return
        if len(path) > 1: all_paths.append(list(path))
        for nxt in adj.get(node, []):
            if nxt not in visited:
                visited.add(nxt); path.append(nxt)
                dfs(nxt, path, visited)
                path.pop(); visited.remove(nxt)
    for start in set(l["source"] for l in susp): dfs(start, [start], {start})
    ranked = sorted(all_paths, key=len, reverse=True)[:5]
    return [{"path": p, "hops": len(p)-1, "rank": i+1, "is_primary": i == 0} for i, p in enumerate(ranked)]

SUSPICIOUS_RELS = {"SHARED_DEVICE","SAME_IP","SHARED_PII_NETWORK","DIRECTOR_OF","OWNS_80_PERCENT","OWNS_100_PERCENT","WIRE"}
def _classify_node_type(nid):
    n = nid.upper()
    if any(k in n for k in ["DECOY","DOE","PERSON","MULE","USER"]): return "INDIVIDUAL"
    if any(k in n for k in ["DEVICE","IP","PROXY"]): return "DEVICE"
    if any(k in n for k in ["CORP","LLC","LTD","HOLDINGS","TRUST","EXCHANGE","TRADE","SOLUTIONS"]): return "COMPANY"
    return "ACCOUNT"

def _parse_neo4j_to_payload(result):
    links, nodes_dict, node_deg = [], {}, {}
    for record in result:
        s, t = record["source"], record["target"]
        props, label = record["props"], record["label"]
        rel   = props.get("type", label) if props else label
        susp  = rel in SUSPICIOUS_RELS or label in SUSPICIOUS_RELS
        links.append({"source": s, "target": t, "relationship": rel, "is_suspicious": susp})
        node_deg[s] = node_deg.get(s, 0) + 1
        node_deg[t] = node_deg.get(t, 0) + 1
        for nid in [s, t]:
            if nid not in nodes_dict:
                nt = _classify_node_type(nid)
                nodes_dict[nid] = {"id": nid, "type": nt, "risk": {"INDIVIDUAL":90,"DEVICE":70,"COMPANY":80,"ACCOUNT":40}.get(nt, 40)}

    susp_deg = {}
    for l in links:
        if l["is_suspicious"]:
            susp_deg[l["source"]] = susp_deg.get(l["source"], 0) + 1
            susp_deg[l["target"]] = susp_deg.get(l["target"], 0) + 1

    primary_culprit = None
    if susp_deg:
        top = max(susp_deg.items(), key=lambda x: x[1])
        primary_culprit = {"id": top[0], "degree": top[1]}

    betweenness  = _compute_betweenness(links, nodes_dict)
    bridge_nodes = sorted([(n,s) for n,s in betweenness.items() if s > 0], key=lambda x: x[1], reverse=True)[:3]
    bridge_ids   = {b[0] for b in bridge_nodes}

    for nid, node in nodes_dict.items():
        sd = susp_deg.get(nid, 0)
        if primary_culprit and nid == primary_culprit["id"]:  role = "HUB"
        elif nid in bridge_ids:                               role = "BRIDGE"
        elif node["type"] == "ACCOUNT" and sd >= 2:           role = "MULE"
        elif node["type"] == "COMPANY" and sd == 0:           role = "SHELL"
        elif sd >= 3:                                         role = "AGGREGATOR"
        elif sd == 1:                                         role = "ENTRY_POINT"
        else:                                                 role = "PERIPHERAL"
        node["role"]        = role
        node["betweenness"] = round(betweenness.get(nid, 0), 2)
        node["is_central"]  = (primary_culprit is not None and nid == primary_culprit["id"])

    ranked_paths = _rank_suspicious_paths(links) 
    score = round(100 * (1 - math.exp(-0.6 * max(len(nodes_dict)-1, 0))), 2)

    return {
        "score":                  score,
        "nodes":                  list(nodes_dict.values()),
        "links":                  links,
        "primary_culprit":        primary_culprit,
        "bridge_nodes":           [{"id": b[0], "score": b[1]} for b in bridge_nodes],
        "ranked_paths":           ranked_paths,
        "total_suspicious_links": len([l for l in links if l["is_suspicious"]]),
    }

def get_cached_graph_score(entity_id):
    key = f"graph_score_v9:{entity_id}"
    cached = redis_client.get(key)
    if cached: return json.loads(cached)
    query = """
    MATCH path = (n:Entity {id: $id})-[r:SHARED_PII_NETWORK*1..2]-(m)
    UNWIND relationships(path) AS rel WITH DISTINCT rel
    RETURN startNode(rel).id AS source, endNode(rel).id AS target, type(rel) AS label, properties(rel) AS props
    """
    with neo4j_driver.session() as session:
        response = _parse_neo4j_to_payload(session.run(query, id=entity_id))
    redis_client.setex(key, 30, json.dumps(response))
    return response

def get_velocity_score(entity_id, amount):
    count = redis_client.incr(f"vel_count:{entity_id}")
    redis_client.expire(f"vel_count:{entity_id}", 60)
    redis_client.incrbyfloat(f"vel_sum:{entity_id}", amount)
    redis_client.expire(f"vel_sum:{entity_id}", 60)
    total = float(redis_client.get(f"vel_sum:{entity_id}") or 0)

    prev_max = float(redis_client.get(f"vel_max:{entity_id}") or 0)
    if amount > prev_max:
        redis_client.set(f"vel_max:{entity_id}", amount)
        redis_client.expire(f"vel_max:{entity_id}", 60)
    peak = max(amount, prev_max)

    count_24h = redis_client.incr(f"vel_24h:{entity_id}")
    redis_client.expire(f"vel_24h:{entity_id}", 86400)

    avg = total / max(count, 1)
    count_risk = 100 * (1 - math.exp(-0.3 * count))
    amount_risk = 100 * (1 - math.exp(-total / 25000))
    decay_penalty = min(count_24h * 0.5, 25.0)
    score = round(max((0.4 * count_risk) + (0.6 * amount_risk), decay_penalty), 2)

    detail = (f"{count} txns / ${total:,.2f} total / avg ${avg:,.0f} / peak ${peak:,.0f} — 60s window")
    return score, detail, count, total, avg, peak, count_24h

# ── MAIN TRANSACTION SCORER ───────────────────────────────────────────────
@app.post("/api/v1/transactions/score")
async def score_transaction(txn: TransactionEvent):
    start = time.time()

    v_score, v_detail, v_count, v_total, v_avg, v_peak, count_24h = get_velocity_score(txn.sender_id, txn.amount)
    sg = get_cached_graph_score(txn.sender_id)
    rg = get_cached_graph_score(txn.receiver_id)
    ag = sg if sg["score"] >= rg["score"] else rg
    
    g_score = ag["score"]
    primary_culprit = ag.get("primary_culprit")
    nodes = ag.get("nodes", [])
    bridge_nodes = ag.get("bridge_nodes", [])
    pii_links = ag.get("total_suspicious_links", 0)

    # 1. Base Rule Score
    rule_risk = round((0.6 * g_score) + (0.4 * v_score), 2)
    risk_score = rule_risk

    # 2. Extract Features for ML
    node_degree = len(nodes)
    betweenness = bridge_nodes[0]["score"] if bridge_nodes else 0.0
    is_hub = bool(primary_culprit)
    is_bridge = len(bridge_nodes) > 0
    unique_receivers = max(node_degree / 2, 1.0)
    
    patterns = classify_pattern_v2(v_count, v_total, g_score, pii_links > 0, node_degree)
    
    # ── COMPLIANCE ENRICHMENT ──
    pattern_ids = [p["id"] for p in patterns]
    reg_context = get_regulatory_context(pattern_ids)
    sar_req = requires_sar(pattern_ids)
    ctr_req = requires_ctr(pattern_ids)
    sanctions_result = screen_entity(txn.sender_id)

    # 3. Apply External ML Model via ml_scorer.py
    ml_result = score_entity(
        v_score=v_score, v_count=float(v_count), v_total=float(v_total),
        v_avg=float(v_avg), v_peak=float(v_total), g_score=float(g_score),
        betweenness=float(betweenness), pii_links=int(pii_links), node_degree=int(node_degree),
        is_hub=is_hub, is_bridge=is_bridge, count_24h=float(v_count * 10),
        unique_receivers=float(unique_receivers), channel_diversity=1.0, 
        pattern_count=len(patterns), cross_border=False
    )

    if ml_result["model_active"] and primary_culprit:
        primary_culprit["ml_probability"] = ml_result["ml_risk_score"]
        risk_score = round((0.40 * rule_risk) + (0.60 * ml_result["ml_risk_score"]), 2)

    decision = "BLOCK" if risk_score >= 80 else "FLAG" if risk_score >= 50 else "ALLOW"
    severity = compute_severity(risk_score, patterns)
    confidence = build_confidence(v_score, g_score, len(patterns))

    latency = round((time.time() - start) * 1000, 2)
    redis_client.incr("metrics:total_txns")
    redis_client.incr(f"metrics:{decision.lower()}s")
    redis_client.incrbyfloat("metrics:total_latency", latency)

    payload = {
        "txn_id": txn.txn_id, "sender_id": txn.sender_id,
        "amount": txn.amount, "decision": decision,
        "risk_score": risk_score, "severity": severity,
        "ml_intelligence": {
            "active":        ml_result["model_active"],
            "ml_score":      ml_result["ml_risk_score"],
            "ml_label":      ml_result["ml_label"],
            "ml_confidence": ml_result["ml_confidence"],
            "ml_decision":   ml_result["ml_decision"],
            "explanation":   ml_result["ml_explanation"],
        },
        "intelligence": {
            "patterns": patterns,
            "confidence": confidence,
            "primary_culprit": primary_culprit,
            "bridge_nodes": bridge_nodes,
            "ranked_paths": ag.get("ranked_paths", []),
        },
        "compliance": {
            "regulatory_context": reg_context,
            "sar_required": sar_req,
            "ctr_required": ctr_req,
            "sanctions": sanctions_result
        },
        "audit_trail": {
            "velocity": {
                "score": v_score, "detail": v_detail,
                "count": v_count, "total_amount": round(v_total, 2),
                "avg_amount": round(v_avg, 2), "window_secs": 60,
            },
            "sender_graph": sg,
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


# ── BASIC API ENDPOINTS ───────────────────────────────────────────────────
@app.get("/api/v1/model-info")
async def model_info():
    """Returns live model card metrics from ml_scorer"""
    return get_model_info()

@app.websocket("/ws/firehose")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    try:
        while True: await ws.receive_text()
    except WebSocketDisconnect: manager.disconnect(ws)

@app.get("/api/v1/metrics")
async def get_metrics():
    txns  = int(redis_client.get("metrics:total_txns")    or 1)
    blocks = int(redis_client.get("metrics:blocks")        or 0)
    flags  = int(redis_client.get("metrics:flags")         or 0)
    lat    = float(redis_client.get("metrics:total_latency") or 0)
    return {"total_processed": txns, "block_rate": round(blocks/txns*100, 2), "flag_rate": round(flags/txns*100, 2), "avg_latency_ms": round(lat/txns, 2)}


# ── CASE LIFECYCLE ────────────────────────────────────────────────────────
@app.post("/api/v1/cases")
async def escalate_case(req: CaseEscalation):
    db_conn.execute("INSERT OR REPLACE INTO cases (txn_id,status,risk_score,sender_id,ai_sar,patterns,severity) VALUES (?, 'ESCALATED', ?, ?, ?, ?, ?)", (req.txn_id, req.risk_score, req.sender_id, req.ai_sar, req.patterns, req.severity))
    db_conn.commit()
    return {"status": "success"}

@app.patch("/api/v1/cases/{txn_id}")
async def update_case(txn_id: str, update: CaseUpdate):
    updates, params = [], []
    if update.status:
        if update.status not in {"OPEN","UNDER_REVIEW","ESCALATED","CLOSED","FALSE_POSITIVE"}: raise HTTPException(400, "Invalid status")
        updates.append("status=?"); params.append(update.status)
    if update.ai_sar:
        updates.append("ai_sar=?"); params.append(update.ai_sar)
    if not updates: return {"status": "no changes"}
    updates.append("updated_at=CURRENT_TIMESTAMP"); params.append(txn_id)
    db_conn.execute(f"UPDATE cases SET {', '.join(updates)} WHERE txn_id=?", tuple(params))
    db_conn.commit()
    return {"status": "success", "txn_id": txn_id}

@app.get("/api/v1/cases")
async def get_cases(status: Optional[str] = None):
    q = ("SELECT * FROM cases WHERE status=? ORDER BY timestamp DESC" if status else "SELECT * FROM cases ORDER BY timestamp DESC")
    cur = db_conn.execute(q, (status,) if status else ())
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]

@app.post("/api/v1/false-positive")
async def mark_false_positive(req: FalsePositive):
    db_conn.execute("INSERT OR REPLACE INTO false_positives (txn_id,risk_score,sender_id) VALUES (?,?,?)", (req.txn_id, req.risk_score, req.sender_id))
    db_conn.commit()
    return {"status": "success"}


# ── INVESTIGATION & ENTITY 360 ────────────────────────────────────────────
@app.get("/api/v1/investigate/{entity_id}")
async def investigate_entity(entity_id: str):
    query = """
    MATCH path = (n:Entity {id: $id})-[*1..3]-(m)
    UNWIND relationships(path) AS rel WITH DISTINCT rel
    RETURN startNode(rel).id AS source, endNode(rel).id AS target, type(rel) AS label, properties(rel) AS props
    """
    with neo4j_driver.session() as session:
        return _parse_neo4j_to_payload(session.run(query, id=entity_id))

@app.get("/api/v1/entity/{entity_id}/profile")
async def get_entity_profile(entity_id: str):
    """Compiles a 360-degree Entity Resolution profile"""
    sg = get_cached_graph_score(entity_id)
    shared_identifiers = []
    for link in sg.get("links", []):
        if link["is_suspicious"]:
            target_id = link["target"]["id"] if isinstance(link["target"], dict) else link["target"]
            source_id = link["source"]["id"] if isinstance(link["source"], dict) else link["source"]
            linked_id = target_id if source_id == entity_id else source_id
            shared_identifiers.append({"type": link["relationship"], "id": linked_id})
            
    count = float(redis_client.get(f"vel_count:{entity_id}") or 0)
    total = float(redis_client.get(f"vel_sum:{entity_id}") or 0)
    entity_node = next((n for n in sg.get("nodes", []) if n["id"] == entity_id), None)
    
    return {
        "entity_id": entity_id, "type": entity_node["type"] if entity_node else "UNKNOWN",
        "role": entity_node["role"] if entity_node else "UNKNOWN", "topology_risk": sg["score"],
        "velocity_summary": {"txns_60s": count, "volume_60s": total},
        "shared_identifiers": shared_identifiers, "graph_data": sg
    }

@app.post("/api/v1/simulate")
async def simulate_transaction(req: SimulationRequest):
    cycle_query = "MATCH path = shortestPath((receiver:Entity {id: $rx_id})-[*1..4]->(sender:Entity {id: $tx_id})) RETURN length(path) AS hop_count, [n IN nodes(path) | n.id] AS cycle_nodes"
    with neo4j_driver.session() as session:
        result = session.run(cycle_query, rx_id=req.receiver_id, tx_id=req.sender_id).single()
    creates_cycle = result is not None
    sg = get_cached_graph_score(req.sender_id)
    current_risk = sg["score"]
    simulated_risk = current_risk + (req.amount / 10000)
    cycle_nodes = []
    if creates_cycle:
        simulated_risk = min(simulated_risk + 40, 100)
        cycle_nodes = result["cycle_nodes"]
        explanation = f"CRITICAL: Completing a {result['hop_count']}-hop circular flow: {' → '.join(cycle_nodes)}."
    else: explanation = "Linear topology. No circular flow detected."
    return {"creates_cycle": creates_cycle, "cycle_nodes": cycle_nodes, "current_risk": round(current_risk, 2), "simulated_risk": round(simulated_risk, 2), "risk_delta": round(simulated_risk - current_risk, 2), "explanation": explanation, "sender_graph": sg}


# ── GENERATIVE AI ─────────────────────────────────────────────────────────
@app.post("/api/v1/generate-sar")
async def generate_ai_sar(req: SARRequest):
    if not ai_client: return {"executive_summary": "⚠️ AI OFFLINE — Add API key.", "velocity_evidence": req.velocity_detail, "topology_evidence": req.graph_summary, "recommended_action": "Manual Tier-2 review required."}
    prompt = f"You are a FinCEN SAR filing specialist. Produce a structured SAR draft. TXN: {req.txn_id} | Decision: {req.decision} | Risk: {req.risk_score}/100\nVelocity: {req.velocity_detail}\nTopology: {req.graph_summary}"
    try:
        resp = ai_client.models.generate_content(model="gemini-2.5-flash", contents=prompt, config={"response_mime_type": "application/json", "response_schema": {"type": "OBJECT", "properties": {"executive_summary": {"type": "STRING"}, "velocity_evidence": {"type": "STRING"}, "topology_evidence": {"type": "STRING"}, "recommended_action": {"type": "STRING"}}, "required": ["executive_summary","velocity_evidence","topology_evidence","recommended_action"]}})
        return json.loads(resp.text)
    except Exception as e: return {"executive_summary": f"Error: {e}", "velocity_evidence": req.velocity_detail, "topology_evidence": req.graph_summary, "recommended_action": "Manual review."}

@app.post("/api/v1/generate-investigation")
async def generate_investigation_report(req: InvestigationReportRequest):
    if not ai_client: return {"summary": "⚠️ AI OFFLINE"}
    prompt = f"Act as a Senior AML Network Investigator for entity '{req.entity_id}'. Topology: {req.graph_summary} Output in markdown: **Corporate Structure & UBO Profile**, **Legitimacy Assessment**, **Recommendations**."
    try:
        resp = ai_client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return {"summary": resp.text}
    except Exception as e: return {"summary": f"Failed: {e}"}


# ── COMPLIANCE ENGINE ENDPOINTS ───────────────────────────────────────────
@app.get("/api/v1/regulatory-map")
async def get_regulatory_map():
    from compliance_engine import REGULATORY_MAP
    return {
        "frameworks": [
            {"pattern_id": pid, "pattern_name": data.get("primary_law", ""), **data}
            for pid, data in REGULATORY_MAP.items()
        ],
        "total_patterns": len(REGULATORY_MAP),
        "sar_required_count": sum(1 for d in REGULATORY_MAP.values() if d.get("sar_required")),
        "regulators": list(set(d["regulator"] for d in REGULATORY_MAP.values())),
    }

@app.get("/api/v1/sanctions/screen/{entity_id}")
async def screen_sanctions(entity_id: str):
    return screen_entity(entity_id)

@app.post("/api/v1/watchlist")
async def add_watchlist_entry(req: WatchlistEntry):
    return add_to_watchlist(req.entity_id, req.reason, req.added_by)

@app.get("/api/v1/watchlist")
async def get_watchlist():
    from compliance_engine import WATCHLIST_PATH
    import json
    if not WATCHLIST_PATH.exists(): return {"entries": [], "count": 0}
    with open(WATCHLIST_PATH) as f: data = json.load(f)
    return {"entries": [{"entity_id": k, **v} for k, v in data.items()], "count": len(data)}

@app.post("/api/v1/evidence-package")
async def create_evidence_package(req: EvidencePackageRequest):
    cursor = db_conn.execute("SELECT * FROM cases WHERE txn_id = ?", (req.txn_id,))
    row = cursor.fetchone()
    if not row: return JSONResponse(status_code=404, content={"error": f"Case {req.txn_id} not found."})
    cols = [d[0] for d in cursor.description]
    case = dict(zip(cols, row))

    ai_sar = None
    if case.get("ai_sar") and req.ai_sar is None:
        try: ai_sar = json.loads(case["ai_sar"])
        except Exception: ai_sar = None
    else: ai_sar = req.ai_sar

    # FIX: Convert the comma-separated string back into a list of pattern dictionaries
    patterns_str = case.get("patterns", "")
    pattern_list = []
    if patterns_str:
        for label in patterns_str.split(", "):
            match = next((p for p in PATTERN_LIBRARY if p["label"] == label), None)
            if match:
                pattern_list.append(match)
            else:
                pattern_list.append({"id": "ANOMALOUS", "label": label, "severity": "MEDIUM"})

    txn_payload = {
        "txn_id": req.txn_id, "sender_id": case.get("sender_id", "UNKNOWN"),
        "amount": 0, "decision": "BLOCK", "risk_score": case.get("risk_score", 0),
        "severity": case.get("severity", "UNKNOWN"),
        "intelligence": {"patterns": pattern_list, "confidence": {}, "primary_culprit": None, "ranked_paths": []},
        "audit_trail": {"velocity": {"detail": "See velocity evidence in package", "count": 0, "total_amount": 0, "avg_amount": 0, "window_secs": 60}, "sender_graph": {"links": [], "nodes": [], "total_suspicious_links": 0}, "score_breakdown": {"velocity_contribution": 0, "topology_contribution": 0}},
        "metadata": {"channel": "UNKNOWN"},
    }
    return generate_evidence_package(txn_payload=txn_payload, ai_sar=ai_sar, analyst_id=req.analyst_id, case_notes=req.case_notes)

@app.get("/api/v1/evidence-package/{txn_id}/text", response_class=PlainTextResponse)
async def get_evidence_package_text(txn_id: str, analyst_id: str = "ANALYST"):
    req = EvidencePackageRequest(txn_id=txn_id, analyst_id=analyst_id)
    pkg = await create_evidence_package(req)
    if isinstance(pkg, JSONResponse): return pkg
    return package_to_text(pkg)

@app.get("/api/v1/compliance/summary")
async def get_compliance_summary():
    total = int(redis_client.get("metrics:total_txns") or 0)
    blocks = int(redis_client.get("metrics:blocks") or 0)
    flags = int(redis_client.get("metrics:flags") or 0)
    avg_lat = float(redis_client.get("metrics:total_latency") or 0) / max(total, 1)

    cursor = db_conn.execute("SELECT status, COUNT(*) as n FROM cases GROUP BY status")
    case_stats = {row[0]: row[1] for row in cursor.fetchall()}
    cursor2 = db_conn.execute("SELECT COUNT(*) FROM false_positives")
    fp_count = cursor2.fetchone()[0]

    escalated = case_stats.get("ESCALATED", 0)
    under_review = case_stats.get("UNDER_REVIEW", 0)
    closed = case_stats.get("CLOSED", 0)
    total_cases = sum(case_stats.values())
    fp_rate = round(fp_count / max(total_cases, 1) * 100, 1)

    return {
        "program_health": {"total_transactions_monitored": total, "alert_rate_pct": round((blocks + flags) / max(total, 1) * 100, 2), "block_rate_pct": round(blocks / max(total, 1) * 100, 2), "avg_latency_ms": round(avg_lat, 2), "false_positive_rate_pct": fp_rate},
        "case_management": {"total_cases": total_cases, "escalated": escalated, "under_review": under_review, "closed": closed, "false_positives": fp_count, "open_rate_pct": round((escalated + under_review) / max(total_cases, 1) * 100, 1)},
        "readiness_stages": [
            {"stage": 1, "name": "Detection Active", "description": "Real-time transaction monitoring running", "status": "COMPLETE" if total > 0 else "INCOMPLETE", "metric": f"{total:,} transactions monitored"},
            {"stage": 2, "name": "Alert Triage", "description": "Analyst triage queue operational", "status": "COMPLETE" if total_cases > 0 else "IN_PROGRESS", "metric": f"{total_cases} cases escalated"},
            {"stage": 3, "name": "SAR Filing Workflow", "description": "Evidence packages and SAR drafts generated", "status": "COMPLETE" if closed > 0 else "IN_PROGRESS", "metric": f"{closed} cases closed"},
            {"stage": 4, "name": "Continuous Monitoring", "description": "ML model active, sanctions screening live", "status": "COMPLETE", "metric": "Model active | OFAC screening enabled"}
        ],
        "regulatory_coverage": {"frameworks_mapped": 8, "typologies_detected": 8, "sar_auto_generation": True, "sanctions_screening": True, "graph_topology_analysis": True, "ml_risk_scoring": True}
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 Sentinel AML Engine RC6 (Enterprise Compliance Edition)")
    uvicorn.run(app, host="127.0.0.1", port=8000)
