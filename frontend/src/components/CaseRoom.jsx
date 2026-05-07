import { useState, useEffect } from "react";
import axios from "axios";
import { Bot, ChevronDown } from "lucide-react";

const API = "http://127.0.0.1:8000/api/v1";

const SEVERITY_CONFIG = {
  CRITICAL: { bg: "#450a0a", border: "#ef4444", badge: "#ef4444", text: "#fca5a5" },
  HIGH: { bg: "#431407", border: "#f97316", badge: "#f97316", text: "#fdba74" },
  MEDIUM: { bg: "#422006", border: "#f59e0b", badge: "#f59e0b", text: "#fcd34d" },
  LOW: { bg: "#052e16", border: "#22c55e", badge: "#22c55e", text: "#86efac" },
};

const STATUS_COLORS = {
  ESCALATED: { bg: "#7f1d1d", color: "#fca5a5" },
  UNDER_REVIEW: { bg: "#1e3a5f", color: "#93c5fd" },
  CLOSED: { bg: "#14532d", color: "#86efac" },
  FALSE_POSITIVE: { bg: "#334155", color: "#94a3b8" },
  OPEN: { bg: "#451a03", color: "#fcd34d" },
};

export default function CaseRoom() {
  const [generatingSar, setGeneratingSar] = useState(null);
  const [cases, setCases] = useState([]);
  const [filter, setFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(null);
  const [expandedId, setExpandedId] = useState(null);

  const fetchCases = async () => {
    setLoading(true);
    try { const res = await axios.get(`${API}/cases`); setCases(res.data); } catch (_) {}
    setLoading(false);
  };

  useEffect(() => { fetchCases(); }, []);

  const updateStatus = async (txnId, newStatus, e) => {
    e.stopPropagation(); setUpdating(txnId);
    try {
      await axios.patch(`${API}/cases/${txnId}`, { status: newStatus });
      await fetchCases();
      if (newStatus === "CLOSED" || newStatus === "FALSE_POSITIVE") setExpandedId(null);
    } catch (_) { alert("Update failed"); }
    setUpdating(null);
  };

  const handleGenerateCaseSar = async (c, e) => {
    e.stopPropagation(); setGeneratingSar(c.txn_id);
    try {
      const gRes = await axios.get(`${API}/investigate/${c.sender_id}`);
      const summary = gRes.data.nodes?.length > 0 ? `Network: ${gRes.data.nodes.length} entities.` : "No significant topology.";
      const sarRes = await axios.post(`${API}/generate-sar`, {
        txn_id: c.txn_id, decision: c.severity === "CRITICAL" ? "BLOCK" : "FLAG",
        risk_score: c.risk_score, velocity_detail: `Identified Patterns: ${c.patterns}`, graph_summary: summary,
      });
      await axios.patch(`${API}/cases/${c.txn_id}`, { ai_sar: JSON.stringify(sarRes.data) });
      await fetchCases();
    } catch (_) { alert("Failed to generate AI SAR."); }
    setGeneratingSar(null);
  };

  const displayed = filter === "ALL" ? cases : cases.filter((c) => c.status === filter);
  const parseSar = (s) => { try { return JSON.parse(s); } catch { return null; } };

  return (
    <div style={{ marginTop: 20 }}>
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
        {["ALL", "ESCALATED", "UNDER_REVIEW", "CLOSED", "FALSE_POSITIVE"].map((s) => (
          <button key={s} onClick={() => { setFilter(s); setExpandedId(null); }}
            style={{ padding: "5px 12px", borderRadius: 4, cursor: "pointer", fontFamily: "monospace", fontSize: "0.8rem", fontWeight: "bold", border: "none", backgroundColor: filter === s ? "#38bdf8" : "#1e293b", color: filter === s ? "#0f172a" : "#64748b" }}>
            {s.replace("_", " ")} <span style={{ opacity: 0.7 }}>({s === "ALL" ? cases.length : cases.filter((c) => c.status === s).length})</span>
          </button>
        ))}
      </div>
      {loading ? <div style={{ color: "#64748b", textAlign: "center", marginTop: 60 }}>Loading cases...</div> : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10, paddingBottom: 40 }}>
          {displayed.map((c) => {
            const sc = STATUS_COLORS[c.status] || STATUS_COLORS.OPEN; const sev = SEVERITY_CONFIG[c.severity] || SEVERITY_CONFIG.MEDIUM;
            const isExpanded = expandedId === c.txn_id; const sarData = parseSar(c.ai_sar);
            return (
              <div key={c.txn_id} onClick={() => setExpandedId(isExpanded ? null : c.txn_id)}
                style={{ backgroundColor: isExpanded ? "#0f172a" : "#1e293b", borderRadius: 8, padding: "14px 18px", border: `1px solid ${isExpanded ? "#38bdf8" : sev.border}`, cursor: "pointer" }}>
                <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
                  <div style={{ flex: "0 0 200px" }}>
                    <div style={{ color: "#fff", fontWeight: "bold", fontSize: "0.95rem" }}>{c.txn_id}</div>
                    <div style={{ marginTop: 4, display: "flex", gap: 6 }}>
                      <span style={{ padding: "2px 6px", backgroundColor: sev.badge, color: "#fff", borderRadius: 3, fontSize: "0.7rem", fontWeight: "bold" }}>{c.severity || "N/A"}</span>
                      <span style={{ padding: "2px 6px", backgroundColor: sc.bg, color: sc.color, borderRadius: 3, fontSize: "0.7rem", fontWeight: "bold" }}>{c.status.replace("_", " ")}</span>
                    </div>
                  </div>
                  <div style={{ flex: "1 1 180px" }}>
                    <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>PRIMARY SUBJECT</div>
                    <div style={{ color: "#e2e8f0", fontSize: "0.88rem", fontWeight: "bold" }}>{c.sender_id}</div>
                  </div>
                  <div style={{ flex: "0 0 90px" }}>
                    <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>RISK</div>
                    <div style={{ color: c.risk_score >= 80 ? "#ef4444" : "#f59e0b", fontWeight: "bold", fontSize: "1.1rem" }}>{c.risk_score?.toFixed(2)}</div>
                  </div>
                  <div style={{ color: "#64748b", marginLeft: "auto" }}>
                    <ChevronDown size={20} style={{ transform: isExpanded ? "rotate(180deg)" : "rotate(0deg)" }} />
                  </div>
                </div>
                {isExpanded && (
                  <div style={{ marginTop: 20, paddingTop: 20, borderTop: "1px solid #334155", cursor: "default" }} onClick={(e) => e.stopPropagation()}>
                    {/* Your expanded logic fits perfectly here (abbreviated for brevity) */}
                    <div style={{ display: "flex", gap: 20 }}>
                       <div style={{ flex: 1, padding: 15, backgroundColor: "#1e293b", borderRadius: 6 }}>
                         <h4 style={{ color: "#38bdf8", margin: "0 0 10px 0" }}><Bot size={16} /> AI Dossier</h4>
                         {sarData ? <div style={{color:"#e2e8f0", fontSize: "0.85rem"}}>{sarData.executive_summary}</div> : <button onClick={(e) => handleGenerateCaseSar(c, e)} style={{padding: "6px 12px", background: "#38bdf8", border: "none", borderRadius: 4, cursor:"pointer"}}>GENERATE SAR NOW</button>}
                       </div>
                       <div style={{ flex: 1, padding: 15, backgroundColor: "#1e293b", borderRadius: 6, border: "1px dashed #475569" }}>
                         <div style={{ color: "#94a3b8", fontSize: "0.7rem", fontWeight: "bold", marginBottom: 10 }}>ADJUDICATION CONTROLS</div>
                         <button onClick={(e) => updateStatus(c.txn_id, "CLOSED", e)} style={{ width: "100%", padding: "8px", backgroundColor: "#14532d", color: "#86efac", border: "1px solid #22c55e", borderRadius: 4, cursor: "pointer", fontWeight: "bold", marginBottom: 8}}>✔ CONFIRM SAR & CLOSE</button>
                         <button onClick={(e) => updateStatus(c.txn_id, "FALSE_POSITIVE", e)} style={{ width: "100%", padding: "8px", backgroundColor: "#334155", color: "#94a3b8", border: "1px solid #475569", borderRadius: 4, cursor: "pointer", fontWeight: "bold"}}>⊘ MARK FALSE POSITIVE</button>
                       </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}