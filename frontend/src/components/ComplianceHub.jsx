/**
 * ComplianceHub.jsx — Sentinel OS Compliance Intelligence Tab
 *
 * Inspired by:
 *   Phana Velocity — Framework Hub, Readiness Stages, Evidence Gathering
 *   Sayari         — Sanctions screening, beneficial ownership
 *   Linkurious     — Investigation export, annotated graph evidence
 *
 * Add this component to App.jsx:
 *   import ComplianceHub from './ComplianceHub'
 *   Then add a 4th tab "COMPLIANCE" that renders <ComplianceHub />
 */

import { useState, useEffect } from 'react'
import axios from 'axios'
import {
  ShieldCheck, AlertTriangle, FileText, Search,
  Download, CheckCircle, Clock, XCircle,
  BookOpen, Scale, Target, Zap
} from 'lucide-react'

const API = 'http://127.0.0.1:8000/api/v1'

// ── Severity colours ─────────────────────────────────────────────────────────
const SEV = {
  CRITICAL: { bg: '#450a0a', border: '#ef4444', text: '#fca5a5', badge: '#ef4444' },
  HIGH:     { bg: '#431407', border: '#f97316', text: '#fdba74', badge: '#f97316' },
  MEDIUM:   { bg: '#422006', border: '#f59e0b', text: '#fcd34d', badge: '#f59e0b' },
  LOW:      { bg: '#052e16', border: '#22c55e', text: '#86efac', badge: '#22c55e' },
}

// ── Stage status icons ────────────────────────────────────────────────────────
const StageIcon = ({ status }) => {
  if (status === 'COMPLETE')     return <CheckCircle size={18} color="#22c55e" />
  if (status === 'IN_PROGRESS')  return <Clock size={18} color="#f59e0b" />
  return <XCircle size={18} color="#64748b" />
}


// ─────────────────────────────────────────────────────────────────────────────
// SECTION 1: AML Program Readiness (Phana Velocity style)
// ─────────────────────────────────────────────────────────────────────────────
const ReadinessPanel = () => {
  const [summary, setSummary] = useState(null)

  useEffect(() => {
    axios.get(`${API}/compliance/summary`)
      .then(r => setSummary(r.data))
      .catch(() => {})
  }, [])

  if (!summary) return (
    <div style={{ color: '#64748b', padding: 40, textAlign: 'center' }}>
      Loading compliance summary...
    </div>
  )

  const { program_health, case_management, readiness_stages, regulatory_coverage } = summary

  return (
    <div>
      {/* Readiness Stages — Phana Velocity's 4-stage model */}
      <h3 style={{ color: '#94a3b8', margin: '0 0 16px', fontSize: '0.85rem',
        letterSpacing: '0.1em' }}>
        AML PROGRAM READINESS
      </h3>

      <div style={{ display: 'flex', gap: 12, marginBottom: 24, flexWrap: 'wrap' }}>
        {readiness_stages.map((stage, i) => {
          const sc = stage.status === 'COMPLETE' ? '#14532d'
                   : stage.status === 'IN_PROGRESS' ? '#422006' : '#1e293b'
          const bc = stage.status === 'COMPLETE' ? '#22c55e'
                   : stage.status === 'IN_PROGRESS' ? '#f59e0b' : '#334155'
          return (
            <div key={i} style={{ flex: '1 1 200px', padding: 16,
              backgroundColor: sc, border: `1px solid ${bc}`, borderRadius: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between',
                alignItems: 'center', marginBottom: 8 }}>
                <span style={{ fontSize: '0.7rem', color: '#94a3b8',
                  fontWeight: 'bold' }}>STAGE {stage.stage}</span>
                <StageIcon status={stage.status} />
              </div>
              <div style={{ color: '#fff', fontWeight: 'bold', marginBottom: 4 }}>
                {stage.name}
              </div>
              <div style={{ color: '#94a3b8', fontSize: '0.78rem', marginBottom: 6 }}>
                {stage.description}
              </div>
              <div style={{ color: bc, fontSize: '0.75rem', fontWeight: 'bold' }}>
                {stage.metric}
              </div>
            </div>
          )
        })}
      </div>

      {/* Health metrics grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))',
        gap: 12, marginBottom: 24 }}>
        {[
          ['Monitored', program_health.total_transactions_monitored.toLocaleString(), Zap, '#38bdf8'],
          ['Alert Rate', `${program_health.alert_rate_pct}%`, AlertTriangle, '#f59e0b'],
          ['Avg Latency', `${program_health.avg_latency_ms.toFixed(1)}ms`, Target, '#22c55e'],
          ['FP Rate', `${program_health.false_positive_rate_pct}%`, XCircle, '#94a3b8'],
          ['Cases Open', case_management.escalated + case_management.under_review, Clock, '#f97316'],
          ['Cases Closed', case_management.closed, CheckCircle, '#22c55e'],
        ].map(([label, val, Icon, color]) => (
          <div key={label} style={{ padding: '12px 16px', backgroundColor: '#0f172a',
            border: '1px solid #334155', borderRadius: 6 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6,
              marginBottom: 6 }}>
              <Icon size={13} color={color} />
              <span style={{ fontSize: '0.68rem', color: '#64748b' }}>{label}</span>
            </div>
            <div style={{ color, fontWeight: 'bold', fontSize: '1.2rem' }}>{val}</div>
          </div>
        ))}
      </div>

      {/* Regulatory coverage checkboxes */}
      <div style={{ padding: 16, backgroundColor: '#0f172a', border: '1px solid #334155',
        borderRadius: 8 }}>
        <div style={{ fontSize: '0.7rem', color: '#64748b', marginBottom: 10,
          letterSpacing: '0.08em' }}>REGULATORY CAPABILITIES ACTIVE</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          {Object.entries(regulatory_coverage).map(([key, val]) => (
            <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 8,
              fontSize: '0.82rem', color: val ? '#22c55e' : '#64748b' }}>
              {val
                ? <CheckCircle size={13} color="#22c55e" />
                : <XCircle size={13} color="#475569" />}
              {key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}


// ─────────────────────────────────────────────────────────────────────────────
// SECTION 2: Regulatory Framework Map (Phana Framework Hub style)
// ─────────────────────────────────────────────────────────────────────────────
const FrameworkMap = () => {
  const [frameworks, setFrameworks] = useState([])
  const [selected,   setSelected]   = useState(null)
  const [filter,     setFilter]     = useState('ALL')

  useEffect(() => {
    axios.get(`${API}/regulatory-map`)
      .then(r => setFrameworks(r.data.frameworks || []))
      .catch(() => {})
  }, [])

  const severities = ['ALL', 'CRIMINAL', 'CRITICAL', 'HIGH', 'MEDIUM']
  const displayed  = filter === 'ALL' ? frameworks
    : frameworks.filter(f => f.severity_class === filter)

  return (
    <div style={{ display: 'flex', gap: 20 }}>
      {/* Left: pattern list */}
      <div style={{ flex: '1 1 300px' }}>
        <div style={{ display: 'flex', gap: 6, marginBottom: 14, flexWrap: 'wrap' }}>
          {severities.map(s => (
            <button key={s} onClick={() => setFilter(s)}
              style={{ padding: '4px 10px', borderRadius: 4, cursor: 'pointer',
                fontFamily: 'monospace', fontSize: '0.75rem', fontWeight: 'bold',
                border: 'none',
                backgroundColor: filter === s ? '#38bdf8' : '#1e293b',
                color:           filter === s ? '#0f172a' : '#64748b' }}>
              {s}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {displayed.map(fw => {
            const sc = SEV[fw.severity_class] || SEV.MEDIUM
            const isSelected = selected?.pattern_id === fw.pattern_id
            return (
              <div key={fw.pattern_id}
                onClick={() => setSelected(isSelected ? null : fw)}
                style={{ padding: '12px 14px', backgroundColor: isSelected ? sc.bg : '#0f172a',
                  border: `1px solid ${isSelected ? sc.border : '#334155'}`,
                  borderRadius: 6, cursor: 'pointer', transition: 'all 0.15s' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between',
                  alignItems: 'center' }}>
                  <div style={{ fontWeight: 'bold', color: '#e2e8f0', fontSize: '0.88rem' }}>
                    {fw.pattern_id.replace(/_/g, ' ')}
                  </div>
                  <span style={{ padding: '2px 6px', backgroundColor: sc.badge,
                    color: '#fff', borderRadius: 3, fontSize: '0.65rem',
                    fontWeight: 'bold' }}>
                    {fw.severity_class}
                  </span>
                </div>
                <div style={{ color: '#64748b', fontSize: '0.75rem', marginTop: 4 }}>
                  {fw.primary_law}
                </div>
                {fw.sar_required && (
                  <div style={{ marginTop: 4, fontSize: '0.68rem', color: '#ef4444',
                    fontWeight: 'bold' }}>⬆ SAR REQUIRED</div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Right: detail panel */}
      <div style={{ flex: '1 1 400px' }}>
        {!selected
          ? <div style={{ color: '#475569', textAlign: 'center', marginTop: 80,
              fontSize: '0.88rem' }}>
              Select a pattern to view regulatory citation details
            </div>
          : (() => {
              const sc = SEV[selected.severity_class] || SEV.MEDIUM
              return (
                <div style={{ padding: 20, backgroundColor: sc.bg,
                  border: `1px solid ${sc.border}`, borderRadius: 8 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between',
                    alignItems: 'center', marginBottom: 16 }}>
                    <h3 style={{ color: '#fff', margin: 0 }}>
                      {selected.pattern_id.replace(/_/g, ' ')}
                    </h3>
                    <span style={{ padding: '3px 8px', backgroundColor: sc.badge,
                      color: '#fff', borderRadius: 4, fontSize: '0.72rem',
                      fontWeight: 'bold' }}>
                      {selected.severity_class}
                    </span>
                  </div>

                  <p style={{ color: '#cbd5e1', fontSize: '0.88rem', lineHeight: 1.6,
                    marginBottom: 16 }}>
                    {selected.description}
                  </p>

                  {[
                    ['Primary Law',      selected.primary_law,     Scale],
                    ['Legal Citation',   selected.citation,         BookOpen],
                    ['FATF Framework',   selected.fatf_rec,         ShieldCheck],
                    ['Regulator',        selected.regulator,        Target],
                    ['Filing Deadline',  selected.filing_deadline,  Clock],
                    ['Penalty',          selected.penalty,          AlertTriangle],
                  ].map(([label, val, Icon]) => (
                    <div key={label} style={{ marginBottom: 10, padding: '8px 12px',
                      backgroundColor: 'rgba(0,0,0,0.3)', borderRadius: 4 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6,
                        marginBottom: 4 }}>
                        <Icon size={12} color={sc.text} />
                        <span style={{ fontSize: '0.68rem', color: '#94a3b8',
                          fontWeight: 'bold', letterSpacing: '0.08em' }}>
                          {label.toUpperCase()}
                        </span>
                      </div>
                      <div style={{ color: '#e2e8f0', fontSize: '0.84rem' }}>{val}</div>
                    </div>
                  ))}

                  <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
                    <div style={{ flex: 1, padding: '8px 12px',
                      backgroundColor: selected.sar_required ? '#7f1d1d' : '#14532d',
                      border: `1px solid ${selected.sar_required ? '#ef4444' : '#22c55e'}`,
                      borderRadius: 4, textAlign: 'center' }}>
                      <div style={{ color: '#fff', fontWeight: 'bold', fontSize: '0.82rem' }}>
                        {selected.sar_required ? '⬆ SAR REQUIRED' : '✓ SAR DISCRETIONARY'}
                      </div>
                    </div>
                    <div style={{ flex: 1, padding: '8px 12px',
                      backgroundColor: selected.ctr_required ? '#7f1d1d' : '#1e293b',
                      border: `1px solid ${selected.ctr_required ? '#ef4444' : '#334155'}`,
                      borderRadius: 4, textAlign: 'center' }}>
                      <div style={{ color: '#fff', fontWeight: 'bold', fontSize: '0.82rem' }}>
                        {selected.ctr_required ? '⬆ CTR REQUIRED' : '✓ CTR NOT REQUIRED'}
                      </div>
                    </div>
                  </div>
                </div>
              )
            })()
        }
      </div>
    </div>
  )
}


// ─────────────────────────────────────────────────────────────────────────────
// SECTION 3: Sanctions Screener (Sayari-inspired)
// ─────────────────────────────────────────────────────────────────────────────
const SanctionsScreener = () => {
  const [entityId,    setEntityId]    = useState('')
  const [result,      setResult]      = useState(null)
  const [loading,     setLoading]     = useState(false)
  const [watchlist,   setWatchlist]   = useState([])
  const [addEntity,   setAddEntity]   = useState('')
  const [addReason,   setAddReason]   = useState('')
  const [addLoading,  setAddLoading]  = useState(false)

  const loadWatchlist = () => {
    axios.get(`${API}/watchlist`).then(r => setWatchlist(r.data.entries || []))
  }

  useEffect(() => { loadWatchlist() }, [])

  const screen = async () => {
    if (!entityId.trim()) return
    setLoading(true)
    try {
      const r = await axios.get(`${API}/sanctions/screen/${entityId.trim()}`)
      setResult(r.data)
    } catch (_) {
      setResult({ status: 'ERROR', matches: [], entity_id: entityId })
    }
    setLoading(false)
  }

  const addToWatchlist = async () => {
    if (!addEntity.trim() || !addReason.trim()) return
    setAddLoading(true)
    await axios.post(`${API}/watchlist`, {
      entity_id: addEntity.trim(), reason: addReason.trim()
    }).catch(() => {})
    loadWatchlist()
    setAddEntity(''); setAddReason('')
    setAddLoading(false)
  }

  const statusConfig = {
    CLEAR:            { color: '#22c55e', bg: '#052e16', label: '✓ CLEAR — No sanctions match' },
    OFAC_MATCH:       { color: '#ef4444', bg: '#450a0a', label: '⚠ OFAC MATCH — Escalate immediately' },
    WATCHLIST_MATCH:  { color: '#f59e0b', bg: '#422006', label: '⚠ INTERNAL WATCHLIST MATCH' },
    REVIEW:           { color: '#f97316', bg: '#431407', label: 'REVIEW — Potential match detected' },
    ERROR:            { color: '#94a3b8', bg: '#1e293b', label: 'Screening error' },
  }

  const inp = { width: '100%', padding: 10, backgroundColor: '#0f172a',
    border: '1px solid #334155', color: '#fff', boxSizing: 'border-box',
    fontFamily: 'monospace', borderRadius: 4 }

  return (
    <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
      {/* Left: Screener */}
      <div style={{ flex: '1 1 320px' }}>
        <h3 style={{ color: '#94a3b8', margin: '0 0 14px', fontSize: '0.85rem',
          letterSpacing: '0.1em' }}>
          SANCTIONS & WATCHLIST SCREENING
        </h3>

        <div style={{ padding: 16, backgroundColor: '#1e293b', borderRadius: 8,
          marginBottom: 16 }}>
          <label style={{ color: '#94a3b8', fontSize: '0.75rem', display: 'block',
            marginBottom: 6 }}>ENTITY ID TO SCREEN</label>
          <input style={inp} value={entityId}
            onChange={e => setEntityId(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && screen()}
            placeholder="e.g. MERIDIAN_HOLDINGS_LLC" />
          <button onClick={screen} disabled={loading}
            style={{ marginTop: 10, width: '100%', padding: 10,
              backgroundColor: '#3b82f6', color: '#fff', border: 'none',
              borderRadius: 4, cursor: 'pointer', fontWeight: 'bold',
              fontFamily: 'monospace' }}>
            {loading ? 'SCREENING...' : 'RUN SANCTIONS SCREEN'}
          </button>
        </div>

        {result && (() => {
          const sc = statusConfig[result.status] || statusConfig.REVIEW
          return (
            <div style={{ padding: 16, backgroundColor: sc.bg,
              border: `1px solid ${sc.color}`, borderRadius: 8 }}>
              <div style={{ color: sc.color, fontWeight: 'bold', fontSize: '0.95rem',
                marginBottom: 8 }}>
                {sc.label}
              </div>
              <div style={{ color: '#94a3b8', fontSize: '0.78rem', marginBottom: 8 }}>
                Entity: <strong style={{ color: '#e2e8f0' }}>{result.entity_id}</strong>
              </div>
              <div style={{ color: '#64748b', fontSize: '0.72rem', marginBottom: 12 }}>
                Screened: {result.screened_at}
                {!result.ofac_loaded && (
                  <span style={{ color: '#f59e0b', marginLeft: 8 }}>
                    ⚠ OFAC list not loaded — internal watchlist only
                  </span>
                )}
              </div>
              {result.matches?.length > 0 && result.matches.map((m, i) => (
                <div key={i} style={{ padding: '8px 10px', backgroundColor: 'rgba(0,0,0,0.4)',
                  borderRadius: 4, marginBottom: 6, fontSize: '0.8rem' }}>
                  <div style={{ color: sc.color, fontWeight: 'bold' }}>
                    {m.source}
                  </div>
                  <div style={{ color: '#cbd5e1', marginTop: 2 }}>{m.reason}</div>
                  {m.matched_token && (
                    <div style={{ color: '#94a3b8', marginTop: 2 }}>
                      Matched token: <strong>{m.matched_token}</strong>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )
        })()}

        {/* Add to watchlist */}
        <div style={{ padding: 16, backgroundColor: '#1e293b', borderRadius: 8,
          marginTop: 16 }}>
          <div style={{ color: '#94a3b8', fontSize: '0.75rem', marginBottom: 10,
            letterSpacing: '0.08em', fontWeight: 'bold' }}>
            ADD TO INTERNAL WATCHLIST
          </div>
          <input style={{ ...inp, marginBottom: 8 }} value={addEntity}
            onChange={e => setAddEntity(e.target.value)}
            placeholder="Entity ID" />
          <input style={{ ...inp, marginBottom: 8 }} value={addReason}
            onChange={e => setAddReason(e.target.value)}
            placeholder="Reason for watchlist (e.g. confirmed mule account)" />
          <button onClick={addToWatchlist} disabled={addLoading}
            style={{ width: '100%', padding: 8, backgroundColor: '#334155',
              color: '#e2e8f0', border: '1px solid #475569', borderRadius: 4,
              cursor: 'pointer', fontFamily: 'monospace', fontSize: '0.82rem' }}>
            {addLoading ? 'ADDING...' : '+ ADD TO WATCHLIST'}
          </button>
        </div>
      </div>

      {/* Right: Watchlist table */}
      <div style={{ flex: '1 1 400px' }}>
        <h3 style={{ color: '#94a3b8', margin: '0 0 14px', fontSize: '0.85rem',
          letterSpacing: '0.1em' }}>
          INTERNAL WATCHLIST ({watchlist.length} entities)
        </h3>

        {watchlist.length === 0
          ? <div style={{ color: '#475569', textAlign: 'center', marginTop: 60,
              fontSize: '0.88rem' }}>
              No entities on internal watchlist yet.
            </div>
          : watchlist.map((entry, i) => (
            <div key={i} style={{ padding: '12px 14px', backgroundColor: '#1e293b',
              border: '1px solid #334155', borderRadius: 6, marginBottom: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between',
                marginBottom: 4 }}>
                <strong style={{ color: '#fff' }}>{entry.entity_id}</strong>
                <span style={{ fontSize: '0.68rem', color: '#94a3b8' }}>
                  {entry.added_by}
                </span>
              </div>
              <div style={{ color: '#f59e0b', fontSize: '0.78rem' }}>{entry.reason}</div>
              <div style={{ color: '#475569', fontSize: '0.7rem', marginTop: 4 }}>
                Added: {entry.added_at?.split('T')[0]}
              </div>
            </div>
          ))
        }
      </div>
    </div>
  )
}


// ─────────────────────────────────────────────────────────────────────────────
// SECTION 4: Evidence Package Generator (Phana Evidence Gathering style)
// ─────────────────────────────────────────────────────────────────────────────
const EvidencePackageGenerator = () => {
  const [txnId,   setTxnId]   = useState('')
  const [notes,   setNotes]   = useState('')
  const [pkg,     setPkg]     = useState(null)
  const [loading, setLoading] = useState(false)
  const [cases,   setCases]   = useState([])

  useEffect(() => {
    axios.get(`${API}/cases`).then(r => setCases(r.data || [])).catch(() => {})
  }, [])

  const generate = async () => {
    if (!txnId.trim()) return
    setLoading(true)
    try {
      const r = await axios.post(`${API}/evidence-package`, {
        txn_id: txnId.trim(), case_notes: notes, analyst_id: 'ANALYST'
      })
      setPkg(r.data)
    } catch (e) {
      alert(e.response?.data?.error || 'Failed to generate package')
    }
    setLoading(false)
  }

  const downloadJson = () => {
    if (!pkg) return
    const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: 'application/json' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href = url; a.download = `${pkg.package_id}.json`; a.click()
  }

  const downloadText = async () => {
    if (!txnId) return
    const r = await axios.get(`${API}/evidence-package/${txnId}/text`)
    const blob = new Blob([r.data], { type: 'text/plain' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href = url; a.download = `${txnId}_evidence.txt`; a.click()
  }

  const inp = { width: '100%', padding: 10, backgroundColor: '#0f172a',
    border: '1px solid #334155', color: '#fff', boxSizing: 'border-box',
    fontFamily: 'monospace', borderRadius: 4 }

  return (
    <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
      <div style={{ flex: '1 1 300px' }}>
        <h3 style={{ color: '#94a3b8', margin: '0 0 14px', fontSize: '0.85rem',
          letterSpacing: '0.1em' }}>
          GENERATE EVIDENCE PACKAGE
        </h3>

        <div style={{ padding: 16, backgroundColor: '#1e293b', borderRadius: 8 }}>
          <label style={{ color: '#94a3b8', fontSize: '0.75rem', display: 'block',
            marginBottom: 6 }}>SELECT ESCALATED CASE</label>
          <select style={{ ...inp, marginBottom: 12 }}
            value={txnId} onChange={e => setTxnId(e.target.value)}>
            <option value="">— Select a case —</option>
            {cases.map(c => (
              <option key={c.txn_id} value={c.txn_id}>
                {c.txn_id} | Risk: {c.risk_score} | {c.status}
              </option>
            ))}
          </select>

          <label style={{ color: '#94a3b8', fontSize: '0.75rem', display: 'block',
            marginBottom: 6 }}>ANALYST NOTES (optional)</label>
          <textarea style={{ ...inp, height: 80, resize: 'vertical', marginBottom: 12 }}
            value={notes} onChange={e => setNotes(e.target.value)}
            placeholder="Add investigation notes for the SAR narrative..." />

          <button onClick={generate} disabled={loading || !txnId}
            style={{ width: '100%', padding: 10, backgroundColor: '#38bdf8',
              color: '#0f172a', border: 'none', borderRadius: 4,
              cursor: txnId ? 'pointer' : 'not-allowed', fontWeight: 'bold',
              fontFamily: 'monospace', marginBottom: 8 }}>
            {loading ? 'GENERATING...' : 'GENERATE PACKAGE'}
          </button>

          {pkg && (
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={downloadJson}
                style={{ flex: 1, padding: 8, backgroundColor: '#1e3a5f',
                  color: '#93c5fd', border: '1px solid #3b82f6',
                  borderRadius: 4, cursor: 'pointer', fontFamily: 'monospace',
                  fontSize: '0.78rem', display: 'flex', alignItems: 'center',
                  justifyContent: 'center', gap: 5 }}>
                <Download size={13}/> JSON
              </button>
              <button onClick={downloadText}
                style={{ flex: 1, padding: 8, backgroundColor: '#14532d',
                  color: '#86efac', border: '1px solid #22c55e',
                  borderRadius: 4, cursor: 'pointer', fontFamily: 'monospace',
                  fontSize: '0.78rem', display: 'flex', alignItems: 'center',
                  justifyContent: 'center', gap: 5 }}>
                <FileText size={13}/> TXT
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Package preview */}
      <div style={{ flex: '2 1 500px' }}>
        {!pkg
          ? <div style={{ color: '#475569', textAlign: 'center', marginTop: 80,
              fontSize: '0.88rem' }}>
              Select an escalated case and click Generate to build the evidence package.
            </div>
          : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {/* Header */}
              <div style={{ padding: 16, backgroundColor: '#1e3a5f',
                border: '1px solid #3b82f6', borderRadius: 8 }}>
                <div style={{ fontSize: '0.7rem', color: '#64748b',
                  marginBottom: 4 }}>PACKAGE ID</div>
                <div style={{ color: '#38bdf8', fontWeight: 'bold',
                  fontSize: '0.9rem' }}>{pkg.package_id}</div>
                <div style={{ color: '#64748b', fontSize: '0.72rem',
                  marginTop: 4 }}>Generated: {pkg.generated_at}</div>
              </div>

              {/* Filing requirements */}
              <div style={{ padding: 14, backgroundColor:
                pkg.filing_requirements.sar_required ? '#450a0a' : '#052e16',
                border: `1px solid ${pkg.filing_requirements.sar_required ? '#ef4444' : '#22c55e'}`,
                borderRadius: 8 }}>
                <div style={{ color: '#fff', fontWeight: 'bold', marginBottom: 8 }}>
                  REGULATORY FILING REQUIREMENTS
                </div>
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap',
                  fontSize: '0.82rem' }}>
                  <div style={{ color: pkg.filing_requirements.sar_required
                    ? '#fca5a5' : '#86efac' }}>
                    {pkg.filing_requirements.sar_required ? '⬆ SAR REQUIRED' : '✓ SAR Discretionary'}
                  </div>
                  <div style={{ color: pkg.filing_requirements.ctr_required
                    ? '#fca5a5' : '#86efac' }}>
                    {pkg.filing_requirements.ctr_required ? '⬆ CTR REQUIRED' : '✓ No CTR'}
                  </div>
                  <div style={{ color: '#94a3b8' }}>
                    Deadline: {pkg.filing_requirements.filing_deadline}
                  </div>
                </div>
              </div>

              {/* Sanctions */}
              <div style={{ padding: 14, backgroundColor: '#1e293b',
                border: '1px solid #334155', borderRadius: 8 }}>
                <div style={{ color: '#94a3b8', fontSize: '0.7rem',
                  marginBottom: 6, fontWeight: 'bold' }}>SANCTIONS SCREENING</div>
                <div style={{ color:
                  pkg.sanctions_screening.ofac_status === 'CLEAR' ? '#22c55e'
                  : pkg.sanctions_screening.ofac_status === 'OFAC_MATCH' ? '#ef4444'
                  : '#f59e0b',
                  fontWeight: 'bold', marginBottom: 6 }}>
                  {pkg.sanctions_screening.ofac_status}
                </div>
                <div style={{ color: '#cbd5e1', fontSize: '0.82rem' }}>
                  {pkg.sanctions_screening.recommendation}
                </div>
              </div>

              {/* Regulatory citations */}
              {pkg.pattern_classification.regulatory_citations.map((r, i) => (
                <div key={i} style={{ padding: 14, backgroundColor: '#0f172a',
                  border: '1px solid #334155', borderRadius: 8 }}>
                  <div style={{ color: '#ef4444', fontWeight: 'bold',
                    fontSize: '0.88rem', marginBottom: 6 }}>
                    {r.primary_law}
                  </div>
                  <div style={{ color: '#94a3b8', fontSize: '0.78rem',
                    marginBottom: 4 }}>{r.citation}</div>
                  <div style={{ color: '#f59e0b', fontSize: '0.75rem' }}>
                    Penalty: {r.penalty}
                  </div>
                </div>
              ))}
            </div>
          )
        }
      </div>
    </div>
  )
}


// ─────────────────────────────────────────────────────────────────────────────
// MAIN: ComplianceHub — 4 sub-tabs
// ─────────────────────────────────────────────────────────────────────────────
export default function ComplianceHub() {
  const [subTab, setSubTab] = useState('readiness')

  const tabs = [
    { id: 'readiness',  label: 'Program Readiness',   Icon: ShieldCheck },
    { id: 'framework',  label: 'Regulatory Framework', Icon: Scale },
    { id: 'sanctions',  label: 'Sanctions Screening',  Icon: Search },
    { id: 'evidence',   label: 'Evidence Packages',    Icon: FileText },
  ]

  return (
    <div style={{ marginTop: 20 }}>
      {/* Sub-tab bar */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 24,
        borderBottom: '1px solid #1e293b', paddingBottom: 12 }}>
        {tabs.map(({ id, label, Icon }) => (
          <button key={id} onClick={() => setSubTab(id)}
            style={{ padding: '8px 16px', display: 'flex', alignItems: 'center',
              gap: 6, borderRadius: 4, cursor: 'pointer', fontFamily: 'monospace',
              fontSize: '0.82rem', fontWeight: 'bold', border: 'none',
              backgroundColor: subTab === id ? '#38bdf8' : '#1e293b',
              color:           subTab === id ? '#0f172a' : '#94a3b8' }}>
            <Icon size={15} /> {label}
          </button>
        ))}
      </div>

      {subTab === 'readiness' && <ReadinessPanel />}
      {subTab === 'framework' && <FrameworkMap />}
      {subTab === 'sanctions' && <SanctionsScreener />}
      {subTab === 'evidence'  && <EvidencePackageGenerator />}
    </div>
  )
}