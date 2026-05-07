import { useState, useEffect, useMemo, useRef, useCallback } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { X } from "lucide-react";

// ─────────────────────────────────────────────────────────────────────────
// ROLE BADGE CONFIG
// ─────────────────────────────────────────────────────────────────────────
const ROLE_COLORS = {
  HUB: "#ef4444",
  BRIDGE: "#f59e0b",
  MULE: "#8b5cf6",
  SHELL: "#06b6d4",
  AGGREGATOR: "#ec4899",
  ENTRY_POINT: "#64748b",
  PERIPHERAL: "#334155",
};

const RoleBadge = ({ role }) =>
  role && role !== "PERIPHERAL" && role !== "UNKNOWN" ? (
    <span
      style={{
        padding: "1px 5px",
        backgroundColor: ROLE_COLORS[role] || "#334155",
        color: "#fff",
        borderRadius: 3,
        fontSize: "0.65rem",
        fontWeight: "bold",
        marginLeft: 4,
        verticalAlign: "middle",
      }}
    >
      {role}
    </span>
  ) : null;

// ─────────────────────────────────────────────────────────────────────────
// GRAPH VISUALIZER
// ─────────────────────────────────────────────────────────────────────────
export default function GraphVisualizer({
  graphDataPayload,
  cycleNodes = [],
  onNodeSelect,
}) {
  const containerRef = useRef(null);
  const graphRef = useRef(null);
  const [dimensions, setDimensions] = useState({ width: 0, height: 400 });
  const [selectedNode, setSelectedNode] = useState(null);

  // FIX 1: Break the infinite resize loop using requestAnimationFrame
  useEffect(() => {
    if (!containerRef.current) return;
    const obs = new ResizeObserver((entries) => {
      window.requestAnimationFrame(() => {
        if (!containerRef.current) return;
        const w = Math.floor(entries[0].contentRect.width);
        if (w > 0) {
          setDimensions((prev) => (prev.width !== w ? { width: w, height: 400 } : prev));
        }
      });
    });
    obs.observe(containerRef.current);
    return () => obs.disconnect();
  }, []);

  // FIX 2: Stop the 5-second polling "blink" by stringifying the dependency
  const cycleString = JSON.stringify(cycleNodes);
  const cycleSet = useMemo(() => new Set(cycleNodes), [cycleString]);

  const graphData = useMemo(() => {
    if (!graphDataPayload?.nodes || !graphDataPayload?.links)
      return { nodes: [], links: [] };

    const primaryId = graphDataPayload.primary_culprit?.id;
    const bridgeIds = new Set(
      (graphDataPayload.bridge_nodes || []).map((b) => b.id),
    );

    const nodes = graphDataPayload.nodes.map((node) => ({
      ...node,
      val:
        node.id === primaryId
          ? Math.max(node.risk / 8, 7)
          : Math.max(node.risk / 10, 4),
      color:
        node.type === "INDIVIDUAL"
          ? "#ef4444"
          : node.type === "DEVICE"
            ? "#8b5cf6"
            : node.type === "COMPANY"
              ? "#f59e0b"
              : "#3b82f6",
      isPrimary: node.id === primaryId,
      isBridge: bridgeIds.has(node.id),
      isInCycle: cycleSet.has(node.id),
    }));

    const links = graphDataPayload.links.map((link) => ({
      ...link,
      label: link.relationship,
      color: link.is_suspicious ? "#ef4444" : "rgba(100,116,139,0.25)",
      width: link.is_suspicious ? 2.5 : 1,
    }));

    return { nodes, links };
  }, [graphDataPayload, cycleSet]);

  const handleNodeClick = useCallback(
    (node) => {
      setSelectedNode(node);
      if (onNodeSelect) onNodeSelect(node);
      if (graphRef.current) {
        graphRef.current.centerAt(node.x, node.y, 600);
        graphRef.current.zoom(2.5, 600);
      }
    },
    [onNodeSelect],
  );

  if (graphData.nodes.length === 0)
    return (
      <div style={{ color: "#64748b", padding: 20 }}>
        No graph links detected.
      </div>
    );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10, width: "100%" }}>
      
      {/* ── GRAPH CONTAINER ── */}
      <div 
        style={{ 
          position: "relative", 
          width: "100%", 
          height: 400, 
          border: "1px solid #334155", 
          borderRadius: 6, 
          overflow: "hidden" 
        }}
      >
        <div ref={containerRef} style={{ position: "absolute", top: 0, left: 0, right: 0, bottom: 0 }}>
          {/* Legend */}
          <div
            style={{
              position: "absolute",
              top: 10,
              left: 10,
              zIndex: 10,
              backgroundColor: "rgba(15,23,42,0.9)",
              padding: "8px 12px",
              borderRadius: 6,
              fontSize: "0.72rem",
              border: "1px solid #334155",
            }}
          >
            {[
              ["#ef4444", "Individual"],
              ["#f59e0b", "Company"],
              ["#8b5cf6", "Device/IP"],
              ["#3b82f6", "Account"],
            ].map(([c, l]) => (
              <div
                key={l}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  marginBottom: 3,
                }}
              >
                <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: c }} />
                {l}
              </div>
            ))}
            <div style={{ borderTop: "1px solid #334155", paddingTop: 4, marginTop: 4 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                <div style={{ width: 12, height: 12, borderRadius: "50%", border: "2px solid #fff", backgroundColor: "transparent" }} />{" "}
                Hub Node
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#f59e0b", border: "1.5px dashed #fff" }} />{" "}
                Bridge
              </div>
            </div>
          </div>

          {dimensions.width > 0 && (
            <ForceGraph2D
              ref={graphRef}
              width={dimensions.width}
              height={400}
              graphData={graphData}
              backgroundColor="#0f172a"
              
              /* FIX 3: Smooth friction, proper warmup, no artificial freezing */
              d3VelocityDecay={0.1}
              warmupTicks={20}

              linkDirectionalArrowLength={6}
              linkDirectionalArrowRelPos={1}
              linkColor={(link) => link.color}
              linkWidth={(link) => link.width}
              linkDirectionalParticles={(link) => (link.is_suspicious ? 4 : 0)}
              linkDirectionalParticleWidth={3}
              linkDirectionalParticleColor={() => "#ef4444"}
              linkDirectionalParticleSpeed={0.005}
              onNodeClick={handleNodeClick}
              nodeCanvasObject={(node, ctx, globalScale) => {
                // Cycle highlight
                if (node.isInCycle) {
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, node.val + 5, 0, 2 * Math.PI);
                  ctx.strokeStyle = "#fbbf24";
                  ctx.lineWidth = 2;
                  ctx.setLineDash([4, 3]);
                  ctx.stroke();
                  ctx.setLineDash([]);
                }

                // Main circle
                ctx.beginPath();
                ctx.arc(node.x, node.y, node.val, 0, 2 * Math.PI);
                ctx.fillStyle = node.color;
                ctx.fill();

                // Primary culprit
                if (node.isPrimary) {
                  ctx.shadowColor = node.color;
                  ctx.shadowBlur = 18;
                  ctx.fill();
                  ctx.shadowBlur = 0;
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, node.val + 3, 0, 2 * Math.PI);
                  ctx.strokeStyle = "#fff";
                  ctx.lineWidth = 1.5;
                  ctx.stroke();
                }

                // Bridge node
                if (node.isBridge && !node.isPrimary) {
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, node.val + 2.5, 0, 2 * Math.PI);
                  ctx.strokeStyle = "#f59e0b";
                  ctx.lineWidth = 1;
                  ctx.setLineDash([3, 3]);
                  ctx.stroke();
                  ctx.setLineDash([]);
                }

                // Selected node
                if (selectedNode?.id === node.id) {
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, node.val + 4, 0, 2 * Math.PI);
                  ctx.strokeStyle = "#38bdf8";
                  ctx.lineWidth = 2;
                  ctx.stroke();
                }

                const fontSize = Math.max(10 / globalScale, 2);
                ctx.font = `bold ${fontSize}px monospace`;
                ctx.textAlign = "center";
                ctx.textBaseline = "top";
                ctx.fillStyle = "#e2e8f0";
                ctx.fillText(node.id, node.x, node.y + node.val + 4);
              }}
              linkCanvasObjectMode={() => "after"}
              linkCanvasObject={(link, ctx, globalScale) => {
                if (!link.is_suspicious) return;
                const s = link.source, e = link.target;
                if (typeof s !== "object" || typeof e !== "object") return;
                const mid = { x: (s.x + e.x) / 2, y: (s.y + e.y) / 2 };
                let angle = Math.atan2(e.y - s.y, e.x - s.x);
                if (angle > Math.PI / 2) angle = -(Math.PI - angle);
                if (angle < -Math.PI / 2) angle = -(-Math.PI - angle);
                const fs = Math.max(9 / globalScale, 2);
                ctx.font = `${fs}px monospace`;
                const tw = ctx.measureText(link.label).width;
                ctx.save();
                ctx.translate(mid.x, mid.y);
                ctx.rotate(angle);
                ctx.fillStyle = "#0f172a";
                ctx.fillRect(-(tw + 4) / 2, -(fs + 2) / 2, tw + 4, fs + 2);
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.fillStyle = "#ef4444";
                ctx.fillText(link.label, 0, 0);
                ctx.restore();
              }}
            />
          )}
        </div>
      </div>

      {/* ── NODE DRILL-DOWN ── */}
      {selectedNode && (
        <div
          style={{
            padding: 14,
            backgroundColor: "#0f172a",
            border: `1px solid ${ROLE_COLORS[selectedNode.role] || "#334155"}`,
            borderRadius: 6,
            position: "relative",
          }}
        >
          <button
            onClick={() => setSelectedNode(null)}
            style={{
              position: "absolute",
              top: 8,
              right: 8,
              background: "none",
              border: "none",
              color: "#64748b",
              cursor: "pointer",
            }}
          >
            <X size={14} />
          </button>
          <div style={{ fontSize: "0.7rem", color: "#64748b", marginBottom: 6 }}>
            NODE INTELLIGENCE
          </div>
          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            <div>
              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>ENTITY ID</div>
              <div style={{ color: "#fff", fontWeight: "bold" }}>
                {selectedNode.id}
                <RoleBadge role={selectedNode.role} />
              </div>
            </div>
            <div>
              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>TYPE</div>
              <div style={{ color: "#e2e8f0" }}>{selectedNode.type}</div>
            </div>
            <div>
              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>BASE RISK</div>
              <div
                style={{
                  color: selectedNode.risk >= 80 ? "#ef4444" : selectedNode.risk >= 60 ? "#f59e0b" : "#22c55e",
                  fontWeight: "bold",
                }}
              >
                {selectedNode.risk}/100
              </div>
            </div>
            <div>
              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>BETWEENNESS</div>
              <div style={{ color: selectedNode.betweenness > 0 ? "#f59e0b" : "#64748b", fontWeight: "bold" }}>
                {selectedNode.betweenness > 0 ? `${selectedNode.betweenness} (bridge node)` : "Not a bridge"}
              </div>
            </div>
            <div>
              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>ROLE ASSESSMENT</div>
              <div style={{ color: ROLE_COLORS[selectedNode.role] || "#64748b", fontWeight: "bold" }}>
                {selectedNode.role || "UNKNOWN"}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}