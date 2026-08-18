"use client";
import { useEffect, useRef } from "react";
import { ShieldCheck, AlertTriangle, ShieldAlert } from "lucide-react";

export function RiskGauge({ score }: { score: number }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const c = ref.current; if (!c) return;
    const ctx = c.getContext("2d")!;
    const DPR = window.devicePixelRatio || 1;
    const W = c.offsetWidth, H = c.offsetHeight;
    c.width = W * DPR; c.height = H * DPR;
    ctx.scale(DPR, DPR);

    const cx = W / 2, cy = H * 0.54;
    const R = Math.min(W, H) * 0.33;
    const LW = 14;
    const START = Math.PI * 0.75, END = Math.PI * 2.25;
    const SWEEP = END - START;

    ctx.clearRect(0, 0, W, H);

    // Track background
    ctx.beginPath(); ctx.arc(cx, cy, R, START, END);
    ctx.lineWidth = LW; ctx.lineCap = "round";
    ctx.strokeStyle = "#e2e8f0"; ctx.stroke();

    // Zone tinting
    [
      { from: 0, to: 0.3, color: "#16a34a" },
      { from: 0.3, to: 0.7, color: "#d97706" },
      { from: 0.7, to: 1.0, color: "#dc2626" },
    ].forEach(({ from, to, color }) => {
      ctx.beginPath(); ctx.arc(cx, cy, R, START + SWEEP * from, START + SWEEP * to);
      ctx.lineWidth = LW; ctx.lineCap = "butt";
      ctx.strokeStyle = color + "22"; ctx.stroke();
    });

    // Active fill
    if (score > 0.001) {
      const ae = START + SWEEP * Math.min(score, 1);
      const g = ctx.createLinearGradient(
        cx + R * Math.cos(START), cy + R * Math.sin(START),
        cx + R * Math.cos(ae),    cy + R * Math.sin(ae)
      );
      if (score < 0.3) { g.addColorStop(0, "#22c55e"); g.addColorStop(1, "#16a34a"); }
      else if (score < 0.7) { g.addColorStop(0, "#22c55e"); g.addColorStop(0.45, "#f59e0b"); g.addColorStop(1, "#d97706"); }
      else { g.addColorStop(0, "#22c55e"); g.addColorStop(0.3, "#f59e0b"); g.addColorStop(0.65, "#ef4444"); g.addColorStop(1, "#dc2626"); }

      ctx.beginPath(); ctx.arc(cx, cy, R, START, ae);
      ctx.lineWidth = LW; ctx.lineCap = "round";
      ctx.strokeStyle = g; ctx.stroke();

      // soft shadow under fill
      ctx.globalAlpha = 0.12;
      ctx.beginPath(); ctx.arc(cx, cy, R + 9, START, ae);
      ctx.lineWidth = 22; ctx.strokeStyle = g; ctx.stroke();
      ctx.globalAlpha = 1;
    }

    // Tick marks
    [0, 0.25, 0.5, 0.75, 1].forEach(t => {
      const a = START + SWEEP * t;
      ctx.beginPath();
      ctx.moveTo(cx + (R - LW / 2 - 6)  * Math.cos(a), cy + (R - LW / 2 - 6)  * Math.sin(a));
      ctx.lineTo(cx + (R + LW / 2 + 4)  * Math.cos(a), cy + (R + LW / 2 + 4)  * Math.sin(a));
      ctx.lineWidth = 1.5; ctx.strokeStyle = "rgba(0,0,0,0.12)"; ctx.stroke();
    });

    // Needle
    const na = START + SWEEP * Math.min(score, 1);
    const col = score < 0.3 ? "#16a34a" : score < 0.7 ? "#d97706" : "#dc2626";
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(na);
    ctx.beginPath(); ctx.moveTo(-16, 0); ctx.lineTo(R - LW / 2 - 14, 0);
    ctx.lineWidth = 2.5; ctx.lineCap = "round";
    ctx.strokeStyle = col;
    ctx.shadowColor = col; ctx.shadowBlur = 8; ctx.stroke();
    ctx.shadowBlur = 0; ctx.restore();

    // Pivot
    ctx.beginPath(); ctx.arc(cx, cy, 8, 0, Math.PI * 2);
    ctx.fillStyle = "#fff"; ctx.fill();
    ctx.lineWidth = 2; ctx.strokeStyle = col; ctx.stroke();
    ctx.beginPath(); ctx.arc(cx, cy, 3, 0, Math.PI * 2);
    ctx.fillStyle = col; ctx.fill();

    // Labels
    const lr = R + LW / 2 + 20;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ["0", "0.25", "0.5", "0.75", "1"].forEach((lbl, i) => {
      const t = i / 4, a = START + SWEEP * t;
      const extra = (i === 0 || i === 4) ? 10 : 0;
      ctx.font      = (i === 0 || i === 4) ? "700 12px Inter,system-ui" : "500 10px Inter,system-ui";
      ctx.fillStyle = (i === 0 || i === 4) ? "#334155" : "#94a3b8";
      ctx.fillText(lbl, cx + (lr + extra) * Math.cos(a), cy + (lr + extra) * Math.sin(a));
    });
  }, [score]);

  const col   = score < 0.3 ? "#16a34a" : score < 0.7 ? "#d97706" : "#dc2626";
  const label = score < 0.3 ? "SAFE"    : score < 0.7 ? "CAUTION" : "DANGER";
  const bg    = score < 0.3 ? "#f0fdf4" : score < 0.7 ? "#fffbeb" : "#fef2f2";
  const bdr   = score < 0.3 ? "#bbf7d0" : score < 0.7 ? "#fde68a" : "#fecaca";
  const Icon  = score < 0.3 ? ShieldCheck : score < 0.7 ? AlertTriangle : ShieldAlert;

  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 20, padding: "20px 20px 18px",
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
    }}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: "#64748b", letterSpacing: "0.6px" }}>RISK SCORE</span>
        <div style={{
          display: "flex", alignItems: "center", gap: 5,
          padding: "4px 10px", borderRadius: 8,
          background: bg, border: `1px solid ${bdr}`,
        }}>
          <Icon size={13} color={col} strokeWidth={2.5} />
          <span style={{ fontSize: 11, fontWeight: 700, color: col, letterSpacing: "0.4px" }}>{label}</span>
        </div>
      </div>

      {/* Big score — sits above arc */}
      <div style={{ textAlign: "center", marginTop: 8, marginBottom: -8, position: "relative", zIndex: 1 }}>
        <span style={{
          fontSize: 52, fontWeight: 800, color: col,
          fontFamily: "'JetBrains Mono',monospace",
          letterSpacing: "-2px", lineHeight: 1,
        }}>{score.toFixed(2)}</span>
      </div>

      {/* Arc canvas */}
      <canvas ref={ref} style={{ width: "100%", height: 210, display: "block" }} />

      <div style={{ height: 1, background: "#f1f5f9", margin: "4px 0 16px" }} />

      {/* Factor bars */}
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {[
          { label: "Gas / Environment", val: score * 0.6, color: "#ef4444" },
          { label: "PPE Violations",    val: score * 0.8, color: "#f59e0b" },
          { label: "Fall Events",       val: score * 0.4, color: "#7c3aed" },
        ].map(({ label, val, color }) => {
          const pct = Math.min(val * 100, 100);
          return (
            <div key={label}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 5 }}>
                <span style={{ fontSize: 12, color: "#64748b", fontWeight: 500 }}>{label}</span>
                <span style={{ fontSize: 12, color: "#334155", fontFamily: "'JetBrains Mono',monospace", fontWeight: 600 }}>
                  {pct.toFixed(0)}%
                </span>
              </div>
              <div style={{ height: 5, background: "#f1f5f9", borderRadius: 99, overflow: "hidden" }}>
                <div style={{
                  height: "100%", width: `${pct}%`, background: color,
                  borderRadius: 99, transition: "width 0.9s cubic-bezier(0.4,0,0.2,1)",
                }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
