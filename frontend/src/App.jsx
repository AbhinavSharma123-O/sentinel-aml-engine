import { useState, useEffect, useMemo, useRef } from "react";
import axios from "axios";
import {
  ShieldAlert, Activity, Network, Filter, Search, Bot, Shield, 
  ThumbsDown, Crosshair, Zap, CheckCircle, Target, Database, 
  ChevronDown, Users, Fingerprint, FileCheck
} from "lucide-react";
import ReactMarkdown from "react-markdown";

// ── IMPORT YOUR NEW COMPONENTS ───────────────────────────────────────────
import CaseRoom from "./components/CaseRoom";
import ComplianceHub from "./components/ComplianceHub";
import GraphVisualizer from "./components/GraphVisualizer";

const API = "http://127.0.0.1:8000/api/v1";

// ── Shared UI Config ──
const card = { backgroundColor: "#1e293b", padding: 20, borderRadius: 8 };
const innerCard = { padding: 15, backgroundColor: "#0f172a", borderRadius: 8, border: "1px solid #334155" };
const btn = (bg, color = "#fff") => ({
  padding: "10px 16px", backgroundColor: bg, color, border: "none", borderRadius: 4,
  cursor: "pointer", fontWeight: "bold", fontFamily: "monospace", display: "flex", alignItems: "center", gap: 6,
});

const SEVERITY_CONFIG = {
  CRITICAL: { bg: "#450a0a", border: "#ef4444", badge: "#ef4444", text: "#fca5a5" },
  HIGH:     { bg: "#431407", border: "#f97316", badge: "#f97316", text: "#fdba74" },
  MEDIUM:   { bg: "#422006", border: "#f59e0b", badge: "#f59e0b", text: "#fcd34d" },
  LOW:      { bg: "#052e16", border: "#22c55e", badge: "#22c55e", text: "#86efac" },
};

const ROLE_COLORS = {
  HUB: "#ef4444", BRIDGE: "#f59e0b", MULE: "#8b5cf6", SHELL: "#06b6d4",
  AGGREGATOR: "#ec4899", ENTRY_POINT: "#64748b", PERIPHERAL: "#334155",
};

const RoleBadge = ({ role }) =>
  role && role !== "PERIPHERAL" && role !== "UNKNOWN" ? (
    <span style={{ padding: "1px 5px", backgroundColor: ROLE_COLORS[role] || "#334155", color: "#fff", borderRadius: 3, fontSize: "0.65rem", fontWeight: "bold", marginLeft: 4, verticalAlign: "middle" }}>
      {role}
    </span>
  ) : null;

const ScoreBreakdown = ({ breakdown }) =>
  breakdown ? (
    <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
      <div style={{ padding: "4px 10px", backgroundColor: "#1e3a5f", border: "1px solid #3b82f6", borderRadius: 4, fontSize: "0.78rem", color: "#93c5fd" }}>
        <Zap size={11} style={{ marginRight: 4, verticalAlign: "middle" }} />
        Velocity {breakdown.velocity_weight}: <strong>{breakdown.velocity_contribution}pts</strong>
      </div>
      <div style={{ padding: "4px 10px", backgroundColor: "#3b1f5e", border: "1px solid #8b5cf6", borderRadius: 4, fontSize: "0.78rem", color: "#c4b5fd" }}>
        <Network size={11} style={{ marginRight: 4, verticalAlign: "middle" }} />
        Topology {breakdown.topology_weight}: <strong>{breakdown.topology_contribution}pts</strong>
      </div>
    </div>
  ) : null;


// ─────────────────────────────────────────────────────────────────────────
// MAIN APP ROUTER & STATE
// ─────────────────────────────────────────────────────────────────────────
export default function App() {
  const [activeTab, setActiveTab] = useState("GOD_VIEW");

  // ── WebSocket & Global State ──
  const [isConnected, setIsConnected] = useState(false);
  const [liveFeed, setLiveFeed] = useState([]);
  const [selectedTxn, setSelectedTxn] = useState(null);
  const [showAlertsOnly, setShowAlertsOnly] = useState(true);
  const [aiSar, setAiSar] = useState(null);
  const [isGenAi, setIsGenAi] = useState(false);
  const [metrics, setMetrics] = useState(null);
  const [caseStatus, setCaseStatus] = useState({});

  const selectedTxnRef = useRef(null);
  useEffect(() => { selectedTxnRef.current = selectedTxn; }, [selectedTxn]);
  useEffect(() => { setAiSar(null); }, [selectedTxn]);

  // ── Entity 360 State ──
  const [invEntity, setInvEntity] = useState("GLOBAL_TRADE_LLC");
  const [entityProfile, setEntityProfile] = useState(null);
  const [labGraph, setLabGraph] = useState(null);
  const [labLoading, setLabLoading] = useState(false);
  const [invAiSummary, setInvAiSummary] = useState(null);
  const [isGenInvAi, setIsGenInvAi] = useState(false);

  useEffect(() => {
    const ws = new WebSocket("ws://127.0.0.1:8000/ws/firehose");
    ws.onopen = () => setIsConnected(true);
    ws.onclose = () => setIsConnected(false);
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data);
      setLiveFeed((prev) => [data, ...prev].slice(0, 100));
      if (data.decision !== "ALLOW") setSelectedTxn(data);
      else if (!selectedTxnRef.current) setSelectedTxn(data);
    };
    return () => ws.close();
  }, []);

  useEffect(() => {
    const fn = async () => { try { const r = await axios.get(`${API}/metrics`); setMetrics(r.data); } catch (_) {} };
    fn(); const id = setInterval(fn, 5000); return () => clearInterval(id);
  }, []);

  const displayedFeed = useMemo(() => {
    const feed = showAlertsOnly ? liveFeed.filter((t) => t.decision !== "ALLOW") : liveFeed;
    return [...feed].sort((a, b) => b.risk_score - a.risk_score);
  }, [liveFeed, showAlertsOnly]);

  const getSuspiciousLinks = () => selectedTxn?.audit_trail?.sender_graph?.links?.filter((l) => l.is_suspicious) ?? [];

  const generateAiSar = async () => {
    if (!selectedTxn) return;
    setIsGenAi(true);
    const g = selectedTxn.audit_trail.sender_graph;
    const summary = g.nodes?.length > 0 ? `Network: ${g.nodes.length} entities, ${g.links?.length ?? 0} linkages, ${g.total_suspicious_links || 0} suspicious.` : "No significant topology.";
    try {
      const r = await axios.post(`${API}/generate-sar`, { txn_id: selectedTxn.txn_id, decision: selectedTxn.decision, risk_score: selectedTxn.risk_score, velocity_detail: selectedTxn.audit_trail.velocity.detail, graph_summary: summary });
      setAiSar(r.data);
    } catch (_) { setAiSar({ executive_summary: "Failed.", velocity_evidence: "", topology_evidence: "", recommended_action: "" }); }
    setIsGenAi(false);
  };

  const handleEscalate = async () => {
    if (!selectedTxn) return;
    const patterns = selectedTxn.intelligence?.patterns?.map((p) => p.label).join(", ") || "";
    try {
      await axios.post(`${API}/cases`, { txn_id: selectedTxn.txn_id, sender_id: selectedTxn.sender_id, risk_score: selectedTxn.risk_score, ai_sar: aiSar ? JSON.stringify(aiSar) : "", patterns, severity: selectedTxn.severity || "MEDIUM" });
      setCaseStatus((prev) => ({ ...prev, [selectedTxn.txn_id]: "ESCALATED" }));
      setActiveTab("CASES");
    } catch (_) { alert("Failed to persist."); }
  };

  const handleFalsePositive = async () => {
    if (!selectedTxn) return;
    try {
      await axios.post(`${API}/false-positive`, { txn_id: selectedTxn.txn_id, sender_id: selectedTxn.sender_id, risk_score: selectedTxn.risk_score });
      setCaseStatus((prev) => ({ ...prev, [selectedTxn.txn_id]: "FALSE_POSITIVE" }));
    } catch (_) { alert("Failed to persist."); }
  };

  const runInvestigate = async (overrideEntity = null) => {
    const targetEntity = overrideEntity || invEntity;
    setInvEntity(targetEntity);
    setLabLoading(true); setInvAiSummary(null); setEntityProfile(null);
    try {
      const r = await axios.get(`${API}/entity/${targetEntity}/profile`);
      setEntityProfile(r.data); setLabGraph(r.data.graph_data);
    } catch (_) { alert("API Error. Ensure backend is running and entity exists."); }
    setLabLoading(false);
  };

  const generateInvDossier = async () => {
    if (!labGraph) return;
    setIsGenInvAi(true);
    const details = (labGraph.links ?? []).map((l) => `${l.source?.id ?? l.source} is ${l.relationship} ${l.target?.id ?? l.target}`).join(". ");
    try {
      const r = await axios.post(`${API}/generate-investigation`, { entity_id: invEntity, graph_summary: details });
      setInvAiSummary(r.data.summary);
    } catch (_) { setInvAiSummary("Failed."); }
    setIsGenInvAi(false);
  };

  return (
    <div style={{ padding: "20px 40px", fontFamily: "monospace", backgroundColor: "#0f172a", color: "#e2e8f0", minHeight: "100vh", overflowX: "hidden" }}>
      
      {/* ── HEADER ── */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderBottom: "1px solid #1e293b", paddingBottom: 15 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <h1 style={{ color: "#38bdf8", margin: 0, display: "flex", alignItems: "center" }}>
            <ShieldAlert style={{ marginRight: 10 }} /> SENTINEL OS
          </h1>
          {metrics && (
            <div style={{ display: "flex", gap: 12, fontSize: "0.78rem", color: "#64748b" }}>
              <span>Processed: <strong style={{ color: "#38bdf8" }}>{metrics.total_processed.toLocaleString()}</strong></span>
              <span>Block: <strong style={{ color: "#ef4444" }}>{metrics.block_rate}%</strong></span>
              <span>Latency: <strong style={{ color: "#22c55e" }}>{metrics.avg_latency_ms}ms</strong></span>
            </div>
          )}
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.8rem", color: isConnected ? "#22c55e" : "#ef4444" }}>
            <div style={{ width: 8, height: 8, borderRadius: "50%", backgroundColor: isConnected ? "#22c55e" : "#ef4444", boxShadow: isConnected ? "0 0 6px #22c55e" : "none" }} />
            {isConnected ? "LIVE" : "DISCONNECTED"}
          </div>
          {[
            ["GOD_VIEW", "TRIAGE QUEUE", Activity],
            ["LAB", "ENTITY 360", Users],
            ["CASES", "CASE ROOM", Database],
            ["COMPLIANCE", "COMPLIANCE GRC", FileCheck],
          ].map(([tab, label, Icon]) => (
            <button key={tab} onClick={() => setActiveTab(tab)} style={{ ...btn(activeTab === tab ? "#38bdf8" : "#1e293b", activeTab === tab ? "#0f172a" : "#94a3b8") }}>
              <Icon size={16} /> {label}
            </button>
          ))}
        </div>
      </div>

      {/* ════════════════════════════════════════
          TAB 1 — TRIAGE QUEUE (Restored inside App.jsx)
      ════════════════════════════════════════ */}
      {activeTab === "GOD_VIEW" && (
        <div style={{ display: "flex", gap: 24, marginTop: 20, flexWrap: "wrap" }}>
          
          {/* Feed Column */}
          <div style={{ ...card, flex: "1 1 300px", minWidth: 0, height: "88vh", display: "flex", flexDirection: "column" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h3 style={{ color: "#94a3b8", margin: 0 }}>LIVE INTERCEPT</h3>
              <button onClick={() => setShowAlertsOnly(!showAlertsOnly)} style={{ display: "flex", alignItems: "center", gap: 5, padding: "4px 9px", backgroundColor: showAlertsOnly ? "#334155" : "transparent", border: "1px solid #475569", color: showAlertsOnly ? "#38bdf8" : "#64748b", borderRadius: 4, cursor: "pointer", fontSize: "0.78rem", fontFamily: "monospace" }}>
                <Filter size={13} /> {showAlertsOnly ? "ALERTS ONLY" : "SHOW ALL"}
              </button>
            </div>
            <div style={{ overflowY: "auto", flex: 1, paddingRight: 4 }}>
              {displayedFeed.length === 0 ? (
                <div style={{ color: "#475569", textAlign: "center", marginTop: 50 }}>{showAlertsOnly ? "No active alerts." : "Awaiting stream..."}</div>
              ) : (
                displayedFeed.map((txn, idx) => {
                  const st = caseStatus[txn.txn_id]; const sev = txn.severity || "LOW"; const sc = SEVERITY_CONFIG[sev] || SEVERITY_CONFIG.LOW;
                  return (
                    <div key={idx} onClick={() => setSelectedTxn(txn)} style={{ backgroundColor: selectedTxn?.txn_id === txn.txn_id ? "#334155" : "#0f172a", padding: "10px 12px", borderRadius: 6, marginBottom: 7, cursor: "pointer", borderLeft: `4px solid ${sc.badge}` }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                        <strong style={{ color: "#fff", fontSize: "0.88rem" }}>{txn.txn_id}</strong>
                        <div style={{ display: "flex", gap: 4 }}>
                          <span style={{ fontSize: "0.65rem", padding: "1px 5px", borderRadius: 3, backgroundColor: sc.badge, color: "#fff", fontWeight: "bold" }}>{sev}</span>
                          <span style={{ fontSize: "0.72rem", padding: "2px 7px", borderRadius: 12, backgroundColor: txn.decision === "BLOCK" ? "#7f1d1d" : txn.decision === "FLAG" ? "#713f12" : "#14532d", color: "#fff" }}>{txn.decision}</span>
                        </div>
                      </div>
                      <div style={{ display: "flex", justifyContent: "space-between", color: "#94a3b8", fontSize: "0.8rem" }}>
                        <span>${txn.amount.toLocaleString()}</span>
                        <span>Risk: <strong style={{ color: txn.risk_score >= 80 ? "#ef4444" : txn.risk_score >= 50 ? "#f59e0b" : "#22c55e" }}>{txn.risk_score}</strong></span>
                      </div>
                      {st && <div style={{ marginTop: 4, fontSize: "0.68rem", color: st === "ESCALATED" ? "#ef4444" : "#94a3b8" }}>{st === "ESCALATED" ? "⬆ ESCALATED" : "✓ FALSE POSITIVE"}</div>}
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* Details Column */}
          <div style={{ ...card, flex: "2 1 600px", minWidth: 0, height: "88vh", overflowY: "auto" }}>
            {!selectedTxn ? <div style={{ color: "#64748b", textAlign: "center", marginTop: 100 }}>Select a transaction to analyze.</div> : (
              (() => {
                const sev = selectedTxn.severity || "MEDIUM"; const sc = SEVERITY_CONFIG[sev] || SEVERITY_CONFIG.MEDIUM;
                const conf = selectedTxn.intelligence?.confidence; const suspLinks = getSuspiciousLinks();
                return (
                  <div>
                    {/* Status Header */}
                    <div style={{ padding: 20, backgroundColor: sc.bg, border: `1px solid ${sc.border}`, borderRadius: 8, display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                      <div>
                        <h2 style={{ margin: 0, color: "#fff" }}>STATUS: {selectedTxn.decision}</h2>
                        <p style={{ margin: "5px 0 0", opacity: 0.85, fontSize: "0.9rem" }}>Target: <strong>{selectedTxn.sender_id}</strong><span style={{ marginLeft: 8, padding: "2px 7px", backgroundColor: sc.badge, color: "#fff", borderRadius: 3, fontSize: "0.72rem", fontWeight: "bold" }}>{sev}</span></p>
                        <ScoreBreakdown breakdown={selectedTxn.audit_trail?.score_breakdown} />
                      </div>
                      <div style={{ textAlign: "right" }}>
                        <div style={{ fontSize: 44, fontWeight: "bold", color: "#fff", lineHeight: 1 }}>{selectedTxn.risk_score}<span style={{ fontSize: 18 }}>/100</span></div>
                        <div style={{ fontSize: "0.78rem", opacity: 0.75, marginTop: 5 }}>{selectedTxn.metadata.latency_ms}ms {selectedTxn.metadata.latency_ms < 100 ? "(Optimal)" : "(Degraded)"}</div>
                      </div>
                    </div>

                    {/* Intelligence Row */}
                    <div style={{ display: "flex", gap: 12, marginTop: 14, flexWrap: "wrap" }}>
                      <div style={{ ...innerCard, flex: 2 }}>
                        <div style={{ fontSize: "0.68rem", color: "#94a3b8", marginBottom: 6 }}>PATTERN CLASSIFIER</div>
                        <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
                          {selectedTxn.intelligence?.patterns?.map((p, i) => {
                            const pc = SEVERITY_CONFIG[p.severity] || SEVERITY_CONFIG.LOW;
                            return <div key={i} title={p.description} style={{ padding: "3px 8px", backgroundColor: pc.bg, border: `1px solid ${pc.badge}`, color: pc.text, borderRadius: 4, fontSize: "0.72rem", fontWeight: "bold", cursor: "help" }}>{p.label}</div>;
                          })}
                        </div>
                      </div>
                      <div style={{ ...innerCard, flex: 1 }}>
                        <div style={{ fontSize: "0.68rem", color: "#94a3b8", marginBottom: 4 }}>PRIMARY CULPRIT (HUB)</div>
                        <div style={{ color: "#fff", fontWeight: "bold", fontSize: "0.9rem" }}><Target size={13} style={{ marginRight: 5, color: "#f59e0b", verticalAlign: "middle" }} /> {selectedTxn.intelligence?.primary_culprit?.id || "None Isolated"}</div>
                        {selectedTxn.ml_intelligence?.ml_score && <div style={{ marginTop: 6, fontSize: "0.72rem", color: "#fbbf24", fontWeight: "bold" }}>ML Probability: {selectedTxn.ml_intelligence.ml_score}%</div>}
                      </div>
                      <div style={{ ...innerCard, flex: 1 }}>
                        <div style={{ fontSize: "0.68rem", color: "#94a3b8", marginBottom: 4 }}>CONFIDENCE</div>
                        <div style={{ color: conf?.level === "HIGH" ? "#22c55e" : conf?.level === "MEDIUM" ? "#f59e0b" : "#94a3b8", fontWeight: "bold", fontSize: "0.9rem", marginBottom: 4 }}>{conf?.level} ({conf?.value})</div>
                        <div style={{ fontSize: "0.72rem", color: "#64748b", lineHeight: 1.4 }}>{conf?.justification}</div>
                      </div>
                    </div>

                    {/* Action Buttons */}
                    <div style={{ display: "flex", gap: 10, marginTop: 14 }}>
                      {caseStatus[selectedTxn.txn_id] === "ESCALATED" ? (
                        <div style={{ flex: 1, padding: 12, backgroundColor: "#14532d", border: "1px solid #22c55e", borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "center", gap: 8, color: "#22c55e", fontWeight: "bold" }}><CheckCircle size={16} /> CASE ESCALATED</div>
                      ) : caseStatus[selectedTxn.txn_id] === "FALSE_POSITIVE" ? (
                        <div style={{ flex: 1, padding: 12, backgroundColor: "#1e293b", border: "1px solid #475569", borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "center", gap: 8, color: "#94a3b8", fontWeight: "bold" }}><CheckCircle size={16} /> MARKED FALSE POSITIVE</div>
                      ) : (
                        <>
                          <button onClick={handleEscalate} style={{ ...btn("#ef4444"), flex: 1 }}><Shield size={16} /> ESCALATE TO CASE</button>
                          <button onClick={handleFalsePositive} style={{ ...btn("#334155"), flex: 1 }}><ThumbsDown size={16} /> MARK FALSE POSITIVE</button>
                        </>
                      )}
                    </div>

                    {/* Evidence Panels */}
                    <div style={{ display: "flex", gap: 14, marginTop: 16 }}>
                      {/* SAR Panel */}
                      <div style={{ ...innerCard, flex: 1 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                          <h4 style={{ color: "#38bdf8", margin: 0, display: "flex", alignItems: "center" }}><Bot size={15} style={{ marginRight: 6 }} /> Auto-SAR</h4>
                          {!aiSar && <button onClick={generateAiSar} disabled={isGenAi} style={{ padding: "4px 10px", backgroundColor: "#38bdf8", color: "#0f172a", border: "none", borderRadius: 4, cursor: "pointer", fontWeight: "bold", fontSize: "0.75rem", fontFamily: "monospace" }}>{isGenAi ? "ANALYZING..." : "GENERATE SAR"}</button>}
                        </div>
                        {aiSar ? (
                          <div style={{ fontSize: "0.82rem", lineHeight: 1.6 }}>
                            {[["EXECUTIVE SUMMARY", "#38bdf8", "executive_summary"], ["VELOCITY EVIDENCE", "#f59e0b", "velocity_evidence"], ["TOPOLOGY EVIDENCE", "#8b5cf6", "topology_evidence"], ["RECOMMENDED ACTION", "#ef4444", "recommended_action"]].map(([label, color, key]) => (
                              <div key={key} style={{ marginBottom: 10 }}>
                                <div style={{ color, fontWeight: "bold", fontSize: "0.72rem", marginBottom: 3 }}>{label}</div>
                                <div style={{ color: "#cbd5e1" }}>{aiSar[key]}</div>
                              </div>
                            ))}
                            <div style={{ fontSize: "0.68rem", color: "#475569", marginTop: 6 }}>⚠ Draft only — not a filed FinCEN SAR</div>
                          </div>
                        ) : <div style={{ opacity: 0.6, fontSize: "0.82rem", color: "#94a3b8" }}><strong>Rule-Based Fallback Active.</strong> AI narrative on demand.</div>}
                      </div>

                      {/* Evidence Ledger */}
                      <div style={{ ...innerCard, flex: 1 }}>
                        <h4 style={{ color: "#f59e0b", margin: "0 0 10px", display: "flex", alignItems: "center" }}><Crosshair size={15} style={{ marginRight: 6 }} /> Evidence Ledger</h4>
                        <div style={{ marginBottom: 8 }}>
                          <div style={{ color: "#94a3b8", fontSize: "0.7rem", marginBottom: 3 }}>VELOCITY (40%)</div>
                          <div style={{ color: "#cbd5e1", fontSize: "0.82rem" }}>{selectedTxn.audit_trail.velocity.detail}</div>
                          {selectedTxn.audit_trail.velocity.avg_amount > 0 && <div style={{ color: "#64748b", fontSize: "0.75rem", marginTop: 2 }}>Window: {selectedTxn.audit_trail.velocity.window_secs}s | Avg: ${selectedTxn.audit_trail.velocity.avg_amount?.toLocaleString()}</div>}
                        </div>
                        <div style={{ marginBottom: 8 }}>
                          <div style={{ color: "#94a3b8", fontSize: "0.7rem", marginBottom: 3 }}>TOPOLOGY (60%) — {suspLinks.length} SUSPICIOUS PATH(S)</div>
                          {suspLinks.map((link, i) => <div key={i} style={{ color: "#ef4444", fontSize: "0.78rem", marginBottom: 3 }}>{link.source?.id ?? link.source}<span style={{ color: "#64748b" }}> →[{link.relationship}]→ </span>{link.target?.id ?? link.target}</div>)}
                        </div>
                        {selectedTxn.intelligence?.ranked_paths?.length > 0 && (
                          <div>
                            <div style={{ color: "#94a3b8", fontSize: "0.7rem", marginBottom: 3 }}>PRIMARY LAUNDERING PATH</div>
                            <div style={{ color: "#ef4444", fontSize: "0.78rem", backgroundColor: "#0f172a", padding: "6px 8px", borderRadius: 4, border: "1px solid #7f1d1d" }}>{selectedTxn.intelligence.ranked_paths[0]?.path?.join(" → ")}<span style={{ color: "#94a3b8", marginLeft: 6 }}>({selectedTxn.intelligence.ranked_paths[0]?.hops} hops)</span></div>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Graph */}
                    {selectedTxn.audit_trail.sender_graph?.score > 0 && (
                      <div style={{ marginTop: 18 }}>
                        <h4 style={{ color: "#94a3b8", margin: "0 0 8px", display: "flex", alignItems: "center" }}><Network size={15} style={{ marginRight: 7, verticalAlign: "middle" }} />Target Pathway Isolation<span style={{ marginLeft: 8, fontSize: "0.72rem", color: "#64748b" }}>Click any node for intelligence drill-down</span></h4>
                        <GraphVisualizer graphDataPayload={selectedTxn.audit_trail.sender_graph} />
                      </div>
                    )}
                  </div>
                );
              })()
            )}
          </div>
        </div>
      )}

      {/* ════════════════════════════════════════
          TAB 2 — ENTITY 360 (Restored inside App.jsx)
      ════════════════════════════════════════ */}
      {activeTab === "LAB" && (
        <div style={{ marginTop: 20 }}>
          <div style={{ ...card, display: "flex", gap: 15, alignItems: "center", marginBottom: 20 }}>
            <Search size={20} color="#94a3b8" />
            <input type="text" value={invEntity} onChange={(e) => setInvEntity(e.target.value)} placeholder="Search Entity ID (e.g., DEVICE_99, GLOBAL_TRADE_LLC)..." style={{ flex: 1, padding: 12, backgroundColor: "#0f172a", border: "1px solid #334155", color: "#fff", fontFamily: "monospace", borderRadius: 6, fontSize: "1rem" }} onKeyDown={(e) => e.key === "Enter" && runInvestigate()} />
            <button onClick={() => runInvestigate()} disabled={labLoading} style={{ ...btn("#3b82f6"), padding: "12px 24px" }}>{labLoading ? "RESOLVING..." : "RUN ENTITY RESOLUTION"}</button>
          </div>

          {labGraph && entityProfile && (
            <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
              <div style={{ ...card, display: "flex", justifyContent: "space-between", alignItems: "center", borderLeft: "4px solid #3b82f6" }}>
                <div>
                  <div style={{ color: "#94a3b8", fontSize: "0.8rem", marginBottom: 5 }}>ENTITY DOSSIER</div>
                  <h1 style={{ margin: 0, color: "#fff", display: "flex", alignItems: "center", gap: 10 }}>
                    {entityProfile.entity_id}
                    <span style={{ fontSize: "0.7rem", padding: "4px 8px", backgroundColor: "#1e3a5f", color: "#93c5fd", borderRadius: 4 }}>{entityProfile.type}</span>
                    <span style={{ fontSize: "0.7rem", padding: "4px 8px", backgroundColor: "#3b1f5e", color: "#c4b5fd", borderRadius: 4 }}>{entityProfile.role}</span>
                  </h1>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ color: "#94a3b8", fontSize: "0.8rem", marginBottom: 5 }}>TOPOLOGY RISK</div>
                  <div style={{ fontSize: "2rem", fontWeight: "bold", color: entityProfile.topology_risk >= 80 ? "#ef4444" : "#f59e0b" }}>{entityProfile.topology_risk.toFixed(1)} <span style={{ fontSize: "1rem", color: "#64748b" }}>/100</span></div>
                </div>
              </div>

              <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
                <div style={{ ...card, flex: "1 1 350px" }}>
                  <h3 style={{ color: "#38bdf8", margin: "0 0 15px", display: "flex", alignItems: "center" }}><Bot size={18} style={{ marginRight: 8 }} /> Contextual Assessment</h3>
                  {!invAiSummary ? (
                    <div style={{ textAlign: "center", padding: "40px 0" }}>
                      <p style={{ color: "#64748b", fontSize: "0.9rem", marginBottom: 15 }}>Generate a Gemini AI dossier to assess corporate structure and legitimacy.</p>
                      <button onClick={generateInvDossier} disabled={isGenInvAi} style={{ ...btn("#38bdf8", "#0f172a"), margin: "0 auto" }}>{isGenInvAi ? "ANALYZING..." : "GENERATE DOSSIER"}</button>
                    </div>
                  ) : <div style={{ color: "#e2e8f0", fontSize: "0.85rem", lineHeight: 1.6, backgroundColor: "#0f172a", padding: 15, borderRadius: 6, border: "1px solid #334155" }}><ReactMarkdown>{invAiSummary}</ReactMarkdown></div>}
                </div>

                <div style={{ ...card, flex: "2 1 500px" }}>
                  <h3 style={{ color: "#94a3b8", margin: "0 0 15px", display: "flex", alignItems: "center" }}><Network size={18} style={{ marginRight: 8 }} /> Local Entity Network</h3>
                  <div style={{ backgroundColor: "#0f172a", borderRadius: 6 }}><GraphVisualizer graphDataPayload={labGraph} /></div>
                </div>

                <div style={{ ...card, flex: "1 1 300px" }}>
                  <h3 style={{ color: "#f59e0b", margin: "0 0 15px", display: "flex", alignItems: "center" }}><Fingerprint size={18} style={{ marginRight: 8 }} /> Shared Identifiers</h3>
                  <p style={{ color: "#64748b", fontSize: "0.75rem", marginBottom: 15 }}>Entities linked via high-risk PII or infrastructure overlap.</p>
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {entityProfile.shared_identifiers?.length === 0 ? (
                      <div style={{ color: "#475569", fontStyle: "italic", fontSize: "0.85rem" }}>No suspicious overlapping identifiers found.</div>
                    ) : entityProfile.shared_identifiers?.map((ident, i) => (
                      <div key={i} style={{ padding: 12, backgroundColor: "#0f172a", borderLeft: "3px solid #ef4444", borderRadius: 4, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <div><div style={{ color: "#94a3b8", fontSize: "0.65rem", fontWeight: "bold", marginBottom: 2 }}>{ident.type}</div><div style={{ color: "#fff", fontSize: "0.85rem", fontWeight: "bold" }}>{ident.id}</div></div>
                        <button onClick={() => runInvestigate(ident.id)} style={{ background: "none", border: "1px solid #334155", color: "#38bdf8", padding: "4px 8px", borderRadius: 4, cursor: "pointer", fontSize: "0.7rem" }}>PIVOT</button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ════════════════════════════════════════
          TAB 3 & 4 — Imported Component Files
      ════════════════════════════════════════ */}
      {activeTab === "CASES" && <CaseRoom />}
      
      {activeTab === "COMPLIANCE" && <ComplianceHub />}
    </div>
  );
}