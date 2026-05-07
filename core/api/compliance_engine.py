"""
compliance_engine.py — Sentinel OS Compliance Intelligence Layer
Inspired by: Phana Velocity (framework mapping), Sayari (sanctions screening)

Three capabilities:
  1. Regulatory Framework Mapper — maps AML patterns → specific laws/regs
  2. Sanctions Screener — screens entities against OFAC SDN + internal watchlist
  3. Evidence Package Generator — builds downloadable compliance evidence bundles

Drop this file next to main.py and import it.
"""

import json
import hashlib
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Optional
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# 1. REGULATORY FRAMEWORK MAPPER
#    Maps each AML typology → precise legal citation + filing requirement
# ─────────────────────────────────────────────────────────────────────────────

REGULATORY_MAP = {
    "STRUCTURING": {
        "primary_law":      "Bank Secrecy Act (BSA) § 5324",
        "citation":         "31 U.S.C. § 5324 — Structuring transactions to evade reporting requirements",
        "fatf_rec":         "FATF Recommendation 29 (Financial intelligence)",
        "sar_required":     True,
        "ctr_required":     True,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "CRIMINAL",
        "description":      "Multiple sub-threshold transactions designed to evade Currency Transaction Report (CTR) filing requirements. Federal criminal offense under 31 U.S.C. § 5324.",
        "regulator":        "FinCEN",
        "penalty":          "Up to 5 years imprisonment + $250,000 fine per violation",
    },
    "VELOCITY_BURST": {
        "primary_law":      "BSA § 5318(g) — Suspicious Activity Reports",
        "citation":         "31 C.F.R. § 1020.320 — SAR filing obligation triggered",
        "fatf_rec":         "FATF Recommendation 20 (Reporting of suspicious transactions)",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "HIGH",
        "description":      "Abnormal transaction velocity exceeding behavioral baseline. Triggers mandatory SAR filing obligation under BSA § 5318(g).",
        "regulator":        "FinCEN",
        "penalty":          "Civil penalty up to $1M per violation for non-filing",
    },
    "MULE_SHELL_NETWORK": {
        "primary_law":      "BSA § 5318(g) + USA PATRIOT Act § 326",
        "citation":         "31 C.F.R. § 1010.230 — Customer Due Diligence (CDD) Rule",
        "fatf_rec":         "FATF Recommendation 10 (Customer due diligence)",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "CRITICAL",
        "description":      "Coordinated network of accounts sharing PII/device identifiers — indicative of mule account operation. Triggers enhanced due diligence (EDD) obligation under FinCEN CDD Rule.",
        "regulator":        "FinCEN / OCC",
        "penalty":          "Civil monetary penalty + potential license revocation",
    },
    "LAYERING": {
        "primary_law":      "18 U.S.C. § 1956 — Money Laundering",
        "citation":         "18 U.S.C. § 1956(a)(1)(B) — Concealment money laundering",
        "fatf_rec":         "FATF Recommendation 20 (Reporting of suspicious transactions)",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "CRITICAL",
        "description":      "Multi-hop fund routing through shell entities to obscure proceeds origin. Federal money laundering offense under 18 U.S.C. § 1956.",
        "regulator":        "DOJ / FinCEN",
        "penalty":          "Up to 20 years imprisonment + forfeiture of laundered amount",
    },
    "PLACEMENT": {
        "primary_law":      "BSA § 5313 — Currency Transaction Reports",
        "citation":         "31 C.F.R. § 1010.311 — CTR filing for transactions > $10,000",
        "fatf_rec":         "FATF Recommendation 10 (Customer due diligence)",
        "sar_required":     True,
        "ctr_required":     True,
        "filing_deadline":  "15 days (CTR) / 30 days (SAR)",
        "severity_class":   "HIGH",
        "description":      "Large initial placement of funds. Triggers Currency Transaction Report (CTR) requirement if >$10,000 cash. SAR required if suspicious regardless of amount.",
        "regulator":        "FinCEN",
        "penalty":          "Civil penalty up to $500K for CTR non-compliance",
    },
    "AGGREGATION": {
        "primary_law":      "BSA § 5318(g) + 18 U.S.C. § 1956",
        "citation":         "31 C.F.R. § 1020.320(a) — SAR mandatory filing",
        "fatf_rec":         "FATF Recommendation 26 (Regulation and supervision of financial institutions)",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "CRITICAL",
        "description":      "Dense multi-entity hub aggregating funds from multiple sources. Indicative of professional money laundering network. Mandatory SAR filing triggered.",
        "regulator":        "FinCEN / Federal Reserve",
        "penalty":          "Civil penalty + deferred prosecution agreement risk",
    },
    "FAN_IN": {
        "primary_law":      "BSA § 5318(g)",
        "citation":         "31 C.F.R. § 1020.320 — Suspicious Activity Report",
        "fatf_rec":         "FATF Recommendation 20",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "HIGH",
        "description":      "Multiple sources converging to single destination — classic smurfing consolidation pattern.",
        "regulator":        "FinCEN",
        "penalty":          "Civil penalty up to $1M per SAR filing failure",
    },
    "ROUND_TRIP": {
        "primary_law":      "18 U.S.C. § 1956(a)(1)(A) — Promotion money laundering",
        "citation":         "18 U.S.C. § 1957 — Engaging in monetary transactions in criminally derived property",
        "fatf_rec":         "FATF Recommendation 20 + Recommendation 3 (Money laundering offence)",
        "sar_required":     True,
        "ctr_required":     False,
        "filing_deadline":  "30 days from detection",
        "severity_class":   "CRITICAL",
        "description":      "Circular fund flow where proceeds return to origin after multi-hop routing. Classic integration phase laundering. Federal criminal offense under 18 U.S.C. §§ 1956-1957.",
        "regulator":        "DOJ / FinCEN",
        "penalty":          "Up to 20 years imprisonment + $500K fine or 2x laundered amount",
    },
    "ANOMALOUS": {
        "primary_law":      "BSA § 5318(g)",
        "citation":         "31 C.F.R. § 1020.320 — Suspicious Activity Report (discretionary)",
        "fatf_rec":         "FATF Recommendation 20",
        "sar_required":     False,
        "ctr_required":     False,
        "filing_deadline":  "File if suspicious activity confirmed within 30 days",
        "severity_class":   "MEDIUM",
        "description":      "Activity exceeds behavioral baseline. SAR discretionary — file if additional investigation confirms suspicious intent.",
        "regulator":        "FinCEN",
        "penalty":          "N/A — discretionary filing",
    },
}

def get_regulatory_context(pattern_ids: list) -> list:
    """
    Returns regulatory citations for each matched pattern.
    Called from score_transaction() to enrich the payload.
    """
    results = []
    for pid in pattern_ids:
        if pid in REGULATORY_MAP:
            ctx = dict(REGULATORY_MAP[pid])
            ctx["pattern_id"] = pid
            results.append(ctx)
    return results

def requires_sar(pattern_ids: list) -> bool:
    return any(REGULATORY_MAP.get(pid, {}).get("sar_required", False) for pid in pattern_ids)

def requires_ctr(pattern_ids: list) -> bool:
    return any(REGULATORY_MAP.get(pid, {}).get("ctr_required", False) for pid in pattern_ids)


# ─────────────────────────────────────────────────────────────────────────────
# 2. SANCTIONS SCREENER  (Sayari-inspired)
#    Screens entity IDs against:
#      - OFAC SDN list (downloaded from treasury.gov)
#      - Internal watchlist (analyst-maintained)
# ─────────────────────────────────────────────────────────────────────────────

OFAC_SDN_URL   = "https://www.treasury.gov/ofac/downloads/sdn.xml"
OFAC_CACHE_PATH = Path("data/ofac_sdn_cache.json")
WATCHLIST_PATH  = Path("data/internal_watchlist.json")

# Internal watchlist — updated by analysts via /api/v1/watchlist endpoints
_INTERNAL_WATCHLIST: dict = {}
_OFAC_NAMES: set = set()
_OFAC_LOADED = False


def _load_internal_watchlist():
    global _INTERNAL_WATCHLIST
    if WATCHLIST_PATH.exists():
        try:
            with open(WATCHLIST_PATH) as f:
                _INTERNAL_WATCHLIST = json.load(f)
        except Exception:
            _INTERNAL_WATCHLIST = {}


def _load_ofac_cache():
    """Load OFAC SDN names from local cache (avoid re-downloading every startup)."""
    global _OFAC_NAMES, _OFAC_LOADED
    if _OFAC_LOADED:
        return

    OFAC_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)

    if OFAC_CACHE_PATH.exists():
        try:
            with open(OFAC_CACHE_PATH) as f:
                data = json.load(f)
            _OFAC_NAMES = set(data.get("names", []))
            _OFAC_LOADED = True
            return
        except Exception:
            pass

    # Try downloading from OFAC
    try:
        print("[Sanctions] Downloading OFAC SDN list from treasury.gov...")
        req = urllib.request.Request(
            OFAC_SDN_URL,
            headers={"User-Agent": "Sentinel-AML/1.0 Compliance-Screening"}
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)
        ns   = {"ofac": "http://tempuri.org/sdnList.xsd"}
        names = set()

        for entry in root.findall(".//ofac:sdnEntry", ns):
            # Last name / entity name
            last = entry.findtext("ofac:lastName", namespaces=ns)
            if last:
                names.add(last.upper().strip())
            # Also extract AKAs
            for aka in entry.findall(".//ofac:aka", ns):
                aka_last = aka.findtext("ofac:lastName", namespaces=ns)
                if aka_last:
                    names.add(aka_last.upper().strip())

        _OFAC_NAMES = names
        with open(OFAC_CACHE_PATH, "w") as f:
            json.dump({"names": list(names), "cached_at": datetime.now().isoformat()}, f)

        print(f"[Sanctions] OFAC SDN loaded: {len(names):,} entries cached.")
        _OFAC_LOADED = True

    except Exception as e:
        print(f"[Sanctions] OFAC download failed: {e}. Screening with internal watchlist only.")
        _OFAC_LOADED = True


def screen_entity(entity_id: str) -> dict:
    """
    Screen an entity against OFAC SDN list and internal watchlist.
    Uses fuzzy keyword matching on entity ID tokens.

    Returns:
        {
            "status": "CLEAR" | "OFAC_MATCH" | "WATCHLIST_MATCH" | "REVIEW",
            "matches": [...],
            "screened_at": "ISO timestamp",
            "ofac_loaded": bool
        }
    """
    _load_ofac_cache()
    _load_internal_watchlist()

    matches = []
    entity_upper = entity_id.upper().replace("_", " ").strip()
    tokens = [t for t in entity_upper.split() if len(t) > 3]

    # Check internal watchlist first (exact match)
    if entity_id in _INTERNAL_WATCHLIST:
        entry = _INTERNAL_WATCHLIST[entity_id]
        matches.append({
            "source":     "INTERNAL_WATCHLIST",
            "match_type": "EXACT",
            "reason":     entry.get("reason", "Flagged by analyst"),
            "added_by":   entry.get("added_by", "SYSTEM"),
            "added_at":   entry.get("added_at", ""),
        })

    # Check OFAC SDN (token-based — entity IDs often contain name fragments)
    if _OFAC_NAMES and tokens:
        for token in tokens:
            # Skip generic words
            if token in {"LLC", "CORP", "LTD", "INC", "ACC", "RAW", "ACCOUNT",
                         "DEVICE", "MULE", "NODE", "PROXY", "TRUST", "TRADE"}:
                continue
            if token in _OFAC_NAMES:
                matches.append({
                    "source":     "OFAC_SDN",
                    "match_type": "TOKEN_MATCH",
                    "matched_token": token,
                    "reason":     "Entity ID token matches OFAC SDN entry",
                })

    if not matches:
        status = "CLEAR"
    elif any(m["source"] == "OFAC_SDN" for m in matches):
        status = "OFAC_MATCH"
    elif any(m["source"] == "INTERNAL_WATCHLIST" for m in matches):
        status = "WATCHLIST_MATCH"
    else:
        status = "REVIEW"

    return {
        "entity_id":    entity_id,
        "status":       status,
        "matches":      matches,
        "screened_at":  datetime.now(timezone.utc).isoformat(),
        "ofac_loaded":  _OFAC_LOADED,
    }


def add_to_watchlist(entity_id: str, reason: str, added_by: str = "ANALYST") -> dict:
    """Add an entity to the internal watchlist. Called from analyst action."""
    _load_internal_watchlist()
    WATCHLIST_PATH.parent.mkdir(parents=True, exist_ok=True)

    _INTERNAL_WATCHLIST[entity_id] = {
        "reason":   reason,
        "added_by": added_by,
        "added_at": datetime.now(timezone.utc).isoformat(),
    }

    with open(WATCHLIST_PATH, "w") as f:
        json.dump(_INTERNAL_WATCHLIST, f, indent=2)

    return {"status": "success", "entity_id": entity_id, "action": "added_to_watchlist"}


# ─────────────────────────────────────────────────────────────────────────────
# 3. EVIDENCE PACKAGE GENERATOR  (Phana-inspired)
#    Builds a complete, structured evidence bundle for SAR/regulatory filing.
#    Output: JSON (machine-readable) + plain text (human-readable)
# ─────────────────────────────────────────────────────────────────────────────

def generate_evidence_package(
    txn_payload: dict,
    ai_sar:      Optional[dict] = None,
    analyst_id:  str = "SYSTEM",
    case_notes:  str = "",
) -> dict:
    """
    Generates a complete compliance evidence package for a flagged transaction.

    Includes:
      - Transaction metadata
      - Velocity evidence (count, amounts, window)
      - Graph topology (suspicious edges, primary path, bridge nodes)
      - Pattern classification with regulatory citations
      - Sanctions screening results
      - AI-generated SAR narrative (if available)
      - Case timeline
      - Audit trail (who generated, when)

    Returns a structured dict ready for JSON export or PDF rendering.
    """
    now     = datetime.now(timezone.utc)
    txn_id  = txn_payload.get("txn_id", "UNKNOWN")
    sender  = txn_payload.get("sender_id", "UNKNOWN")
    amount  = txn_payload.get("amount", 0)
    decision= txn_payload.get("decision", "UNKNOWN")
    risk    = txn_payload.get("risk_score", 0)
    severity= txn_payload.get("severity", "UNKNOWN")

    # Extract intelligence
    intelligence   = txn_payload.get("intelligence", {})
    patterns       = intelligence.get("patterns", [])
    confidence     = intelligence.get("confidence", {})
    primary_culprit= intelligence.get("primary_culprit", {})
    ranked_paths   = intelligence.get("ranked_paths", [])

    # Extract audit trail
    audit          = txn_payload.get("audit_trail", {})
    velocity       = audit.get("velocity", {})
    sender_graph   = audit.get("sender_graph", {})
    score_breakdown= audit.get("score_breakdown", {})

    # Regulatory context
    pattern_ids = [p["id"] for p in patterns]
    reg_context = get_regulatory_context(pattern_ids)
    sar_required_flag = requires_sar(pattern_ids)
    ctr_required_flag = requires_ctr(pattern_ids)

    # Sanctions screening
    sender_screen = screen_entity(sender)

    # Build primary suspicious path string
    primary_path_str = ""
    if ranked_paths:
        pp = ranked_paths[0]
        primary_path_str = " → ".join(pp.get("path", []))

    # Suspicious links summary
    susp_links = [
        l for l in sender_graph.get("links", []) if l.get("is_suspicious")
    ]
    susp_links_text = "; ".join([
        f"{l.get('source','?')} →[{l.get('relationship','?')}]→ {l.get('target','?')}"
        for l in susp_links[:10]
    ])

    # Evidence package document
    package = {
        # ── Header ──────────────────────────────────────────────
        "package_id":        f"EVP-{txn_id}-{now.strftime('%Y%m%d%H%M%S')}",
        "generated_at":      now.isoformat(),
        "generated_by":      analyst_id,
        "sentinel_version":  "RC4",
        "document_type":     "AML_EVIDENCE_PACKAGE",

        # ── Regulatory filing flags ──────────────────────────────
        "filing_requirements": {
            "sar_required":       sar_required_flag,
            "ctr_required":       ctr_required_flag,
            "filing_deadline":    "30 days from detection" if sar_required_flag else "N/A",
            "filing_institution": "[INSTITUTION NAME — FILL BEFORE FILING]",
            "fincen_form":        "FinCEN Form 111" if sar_required_flag else "N/A",
        },

        # ── Subject information ──────────────────────────────────
        "subject": {
            "entity_id":      sender,
            "transaction_id": txn_id,
            "amount":         amount,
            "channel":        txn_payload.get("metadata", {}).get("channel", "UNKNOWN"),
            "decision":       decision,
            "risk_score":     risk,
            "severity":       severity,
        },

        # ── Sanctions screening ──────────────────────────────────
        "sanctions_screening": {
            "ofac_status":    sender_screen["status"],
            "matches":        sender_screen["matches"],
            "screened_at":    sender_screen["screened_at"],
            "ofac_list_loaded": sender_screen["ofac_loaded"],
            "recommendation": (
                "IMMEDIATELY ESCALATE TO BSA OFFICER — OFAC match detected"
                if sender_screen["status"] == "OFAC_MATCH"
                else "No sanctions match — proceed with standard SAR workflow"
            ),
        },

        # ── Crime pattern classification ─────────────────────────
        "pattern_classification": {
            "detected_patterns": patterns,
            "regulatory_citations": reg_context,
            "primary_violation":  reg_context[0]["primary_law"] if reg_context else "Under review",
            "confidence":         confidence,
        },

        # ── Velocity evidence ────────────────────────────────────
        "velocity_evidence": {
            "transaction_count_60s":  velocity.get("count", 0),
            "total_volume_60s":       velocity.get("total_amount", 0),
            "avg_amount_60s":         velocity.get("avg_amount", 0),
            "window_seconds":         velocity.get("window_secs", 60),
            "velocity_detail":        velocity.get("detail", ""),
            "velocity_risk_score":    audit.get("score_breakdown", {}).get("velocity_contribution", 0),
        },

        # ── Topological evidence ─────────────────────────────────
        "topology_evidence": {
            "graph_risk_score":       score_breakdown.get("topology_contribution", 0),
            "total_suspicious_links": sender_graph.get("total_suspicious_links", 0),
            "network_entities":       len(sender_graph.get("nodes", [])),
            "suspicious_links":       susp_links_text,
            "primary_culprit_node":   primary_culprit.get("id", "None") if primary_culprit else "None",
            "primary_culprit_degree": primary_culprit.get("degree", 0) if primary_culprit else 0,
            "primary_laundering_path": primary_path_str,
            "path_hops":              ranked_paths[0].get("hops", 0) if ranked_paths else 0,
        },

        # ── Score breakdown ──────────────────────────────────────
        "risk_score_breakdown": {
            "final_risk_score":       risk,
            "decision":               decision,
            "velocity_contribution":  score_breakdown.get("velocity_contribution", 0),
            "topology_contribution":  score_breakdown.get("topology_contribution", 0),
            "velocity_weight":        "40%",
            "topology_weight":        "60%",
            "decision_threshold":     "BLOCK ≥ 80 | FLAG ≥ 50 | ALLOW < 50",
        },

        # ── AI SAR narrative ─────────────────────────────────────
        "ai_sar_draft": ai_sar or {
            "executive_summary": "AI narrative not yet generated. Click 'Generate SAR' in Sentinel OS.",
            "velocity_evidence": velocity.get("detail", ""),
            "topology_evidence": susp_links_text,
            "recommended_action": "Manual Tier-2 review required.",
        },

        # ── Analyst notes ────────────────────────────────────────
        "analyst_notes": case_notes,

        # ── Disclaimer ───────────────────────────────────────────
        "disclaimer": (
            "THIS IS A DRAFT EVIDENCE PACKAGE generated by Sentinel OS automated "
            "analysis. It must be reviewed and approved by a qualified BSA Officer "
            "before submission to FinCEN. This document does not constitute legal "
            "advice. Sentinel OS is not liable for regulatory outcomes arising from "
            "reliance on this automated output without human review."
        ),
    }

    return package


def package_to_text(pkg: dict) -> str:
    """Converts an evidence package to human-readable plain text for SAR filing."""
    lines = [
        "═" * 70,
        "SENTINEL OS — AML EVIDENCE PACKAGE",
        f"Package ID   : {pkg['package_id']}",
        f"Generated    : {pkg['generated_at']}",
        f"Generated by : {pkg['generated_by']}",
        "═" * 70,
        "",
        "REGULATORY FILING REQUIREMENTS",
        "─" * 40,
        f"SAR Required : {'YES — File within 30 days' if pkg['filing_requirements']['sar_required'] else 'NO — Review discretionary'}",
        f"CTR Required : {'YES — File within 15 days' if pkg['filing_requirements']['ctr_required'] else 'NO'}",
        f"FinCEN Form  : {pkg['filing_requirements']['fincen_form']}",
        "",
        "SUBJECT INFORMATION",
        "─" * 40,
        f"Entity ID    : {pkg['subject']['entity_id']}",
        f"Transaction  : {pkg['subject']['transaction_id']}",
        f"Amount       : ${pkg['subject']['amount']:,.2f}",
        f"Risk Score   : {pkg['subject']['risk_score']}/100",
        f"Decision     : {pkg['subject']['decision']}",
        f"Severity     : {pkg['subject']['severity']}",
        "",
        "SANCTIONS SCREENING",
        "─" * 40,
        f"OFAC Status  : {pkg['sanctions_screening']['ofac_status']}",
        f"Recommendation: {pkg['sanctions_screening']['recommendation']}",
    ]

    if pkg['sanctions_screening']['matches']:
        for m in pkg['sanctions_screening']['matches']:
            lines.append(f"  ⚠️  MATCH: {m['source']} — {m.get('reason','')}")

    lines += [
        "",
        "PATTERN CLASSIFICATION",
        "─" * 40,
    ]
    for p in pkg['pattern_classification']['detected_patterns']:
        lines.append(f"  [{p['severity']}] {p['label']}")
        lines.append(f"    {p.get('description', '')}")

    lines += [
        "",
        "REGULATORY CITATIONS",
        "─" * 40,
    ]
    for r in pkg['pattern_classification']['regulatory_citations']:
        lines.append(f"  {r['primary_law']}")
        lines.append(f"  Citation: {r['citation']}")
        lines.append(f"  FATF: {r['fatf_rec']}")
        lines.append(f"  Penalty: {r['penalty']}")
        lines.append("")

    lines += [
        "VELOCITY EVIDENCE",
        "─" * 40,
        f"  {pkg['velocity_evidence']['velocity_detail']}",
        f"  Risk contribution: {pkg['velocity_evidence']['velocity_risk_score']} pts (40% weight)",
        "",
        "TOPOLOGICAL EVIDENCE",
        "─" * 40,
        f"  Suspicious links  : {pkg['topology_evidence']['total_suspicious_links']}",
        f"  Network entities  : {pkg['topology_evidence']['network_entities']}",
        f"  Primary culprit   : {pkg['topology_evidence']['primary_culprit_node']}",
        f"  Primary path      : {pkg['topology_evidence']['primary_laundering_path']}",
        f"  Risk contribution : {pkg['topology_evidence']['graph_risk_score']} pts (60% weight)",
        "",
        "AI SAR DRAFT NARRATIVE",
        "─" * 40,
        f"Executive Summary: {pkg['ai_sar_draft'].get('executive_summary', '')}",
        f"Velocity Evidence: {pkg['ai_sar_draft'].get('velocity_evidence', '')}",
        f"Topology Evidence: {pkg['ai_sar_draft'].get('topology_evidence', '')}",
        f"Recommended Action: {pkg['ai_sar_draft'].get('recommended_action', '')}",
        "",
        "─" * 70,
        "DISCLAIMER",
        pkg['disclaimer'],
        "═" * 70,
    ]

    return "\n".join(lines)