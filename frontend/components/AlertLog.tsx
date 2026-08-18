"use client";
import { BellRing, ShieldCheck } from "lucide-react";
import type { Alert } from "@/lib/types";

function fmt(iso: string) {
  return new Date(iso.endsWith("Z") ? iso : iso + "Z")
    .toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

export function AlertLog({ alerts }: { alerts: Alert[] }) {
  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 20, padding: 20,
      display: "flex", flexDirection: "column", height: 300,
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <span style={{ fontSize: 14, fontWeight: 700, color: "#0f172a" }}>Alert Log</span>
        <span style={{
          fontSize: 11, fontWeight: 700, padding: "3px 10px", borderRadius: 7,
          background: alerts.length > 0 ? "#fef2f2" : "#f8fafc",
          color: alerts.length > 0 ? "#dc2626" : "#94a3b8",
          border: `1px solid ${alerts.length > 0 ? "#fecaca" : "#e2e8f0"}`,
        }}>{alerts.length} total</span>
      </div>

      <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}
        className="scrollbar-thin">
        {alerts.length === 0 ? (
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 10 }}>
            <div style={{
              width: 48, height: 48, borderRadius: 14,
              background: "#f0fdf4", border: "1px solid #bbf7d0",
              display: "flex", alignItems: "center", justifyContent: "center",
            }}>
              <ShieldCheck size={24} color="#16a34a" />
            </div>
            <span style={{ fontSize: 13, color: "#64748b", fontWeight: 500 }}>No alerts triggered</span>
          </div>
        ) : alerts.slice(0, 20).map((a, i) => (
          <div key={i} className="animate-slide-up" style={{
            background: "#fef2f2", border: "1px solid #fecaca",
            borderRadius: 12, padding: "10px 14px",
            display: "flex", alignItems: "center", gap: 12,
          }}>
            <div style={{
              width: 34, height: 34, borderRadius: 9,
              background: "#fff", border: "1px solid #fecaca",
              display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
            }}>
              <BellRing size={16} color="#dc2626" strokeWidth={2} />
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: "#0f172a" }}>{a.reason}</div>
              <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 2 }}>
                Risk: <span style={{ color: "#dc2626", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700 }}>
                  {(a.risk_score * 100).toFixed(0)}%
                </span>
              </div>
            </div>
            <span style={{ fontSize: 10, color: "#94a3b8", fontFamily: "'JetBrains Mono',monospace", flexShrink: 0 }}>
              {fmt(a.triggered_at)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
