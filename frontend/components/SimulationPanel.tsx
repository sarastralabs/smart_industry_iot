"use client";
import { useState } from "react";
import { FlaskConical, Zap, Trash2, Wind, HardHat, TriangleAlert } from "lucide-react";
import { postSensor, postDetection, clearHistory } from "@/lib/api";

const SCENARIOS = {
  normal:    { gas_raw: 310, temperature_c: 28.0, humidity_pct: 55, color: "#16a34a" },
  risky:     { gas_raw: 620, temperature_c: 38.0, humidity_pct: 52, color: "#d97706" },
  gas_leak:  { gas_raw: 890, temperature_c: 33.0, humidity_pct: 48, color: "#ea580c" },
  high_temp: { gas_raw: 360, temperature_c: 47.0, humidity_pct: 30, color: "#dc2626" },
  emergency: { gas_raw: 940, temperature_c: 49.0, humidity_pct: 25, color: "#991b1b" },
};

const VISION_SCENARIOS = ["combined", "safe", "ppe", "fall"];

const QUICK = [
  { label: "Fall",       Icon: TriangleAlert, fn: () => postDetection("fall",      0.94), color: "#dc2626" },
  { label: "Gas Spike",  Icon: Wind,          fn: () => postSensor({ gas_raw: 950, temperature_c: 44, humidity_pct: 28 }), color: "#ea580c" },
  { label: "No Helmet",  Icon: HardHat,       fn: () => postDetection("no_helmet", 0.87), color: "#d97706" },
];

export function SimulationPanel() {
  const [active, setActive] = useState("normal");
  const [vision, setVision] = useState("combined");
  const [msg,    setMsg]    = useState("");
  const [loading, setLoading] = useState("");

  const run = async (key: string, fn: () => Promise<any>) => {
    setLoading(key);
    try { await fn(); setMsg(`Done: ${key}`); }
    catch { setMsg(`Failed: ${key}`); }
    finally { setLoading(""); setTimeout(() => setMsg(""), 3000); }
  };

  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 20, overflow: "hidden",
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
    }}>
      {/* Header */}
      <div style={{
        padding: "14px 24px",
        borderBottom: "1px solid #f1f5f9",
        display: "flex", justifyContent: "space-between", alignItems: "center",
        background: "#fafafa",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FlaskConical size={16} color="#6366f1" strokeWidth={2} />
          <span style={{ fontSize: 14, fontWeight: 700, color: "#0f172a" }}>Simulation Controls</span>
        </div>
        <span style={{ fontSize: 11, color: "#94a3b8", fontWeight: 500 }}>Software-only — no hardware needed</span>
      </div>

      <div style={{ padding: "20px 24px", display: "flex", flexWrap: "wrap", gap: 28 }}>
        {/* Sensor Scenario */}
        <div>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.6px", marginBottom: 10 }}>
            SENSOR SCENARIO
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {Object.entries(SCENARIOS).map(([key, cfg]) => (
              <button key={key} disabled={loading === key}
                onClick={() => run(key, async () => { await postSensor(cfg); setActive(key); })}
                style={{
                  padding: "7px 16px", borderRadius: 8,
                  border: `1px solid ${active === key ? cfg.color : "#e2e8f0"}`,
                  background: active === key ? `${cfg.color}10` : "#fff",
                  fontSize: 12, fontWeight: 600, cursor: "pointer",
                  color: active === key ? cfg.color : "#64748b",
                  transition: "all 0.15s",
                }}>{key.replace("_", " ")}</button>
            ))}
          </div>
        </div>

        {/* Vision Scenario */}
        <div>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.6px", marginBottom: 10 }}>
            VISION SCENARIO
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {VISION_SCENARIOS.map((v) => (
              <button key={v}
                onClick={() => { setVision(v); setMsg(`Vision: ${v} — restart vision_service to apply`); }}
                style={{
                  padding: "7px 16px", borderRadius: 8,
                  border: `1px solid ${vision === v ? "#6366f1" : "#e2e8f0"}`,
                  background: vision === v ? "#eef2ff" : "#fff",
                  fontSize: 12, fontWeight: 600, cursor: "pointer",
                  color: vision === v ? "#4f46e5" : "#64748b",
                  transition: "all 0.15s",
                }}>{v}</button>
            ))}
          </div>
        </div>

        {/* Quick Inject */}
        <div>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#94a3b8", letterSpacing: "0.6px", marginBottom: 10 }}>
            QUICK INJECT
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {QUICK.map(({ label, Icon, fn, color }) => (
              <button key={label} disabled={loading === label}
                onClick={() => run(label, fn)}
                style={{
                  padding: "7px 14px", borderRadius: 8,
                  border: `1px solid ${color}30`,
                  background: `${color}08`,
                  fontSize: 12, fontWeight: 600, cursor: "pointer",
                  color, display: "flex", alignItems: "center", gap: 6,
                  transition: "all 0.15s",
                }}>
                <Icon size={13} strokeWidth={2.5} />
                {label}
              </button>
            ))}

            <button
              onClick={() => run("clear", async () => {
                if (!confirm("Clear all history?")) return;
                await clearHistory();
                setTimeout(() => window.location.reload(), 300);
              })}
              style={{
                padding: "7px 14px", borderRadius: 8,
                border: "1px solid #fecaca",
                background: "#fef2f2",
                fontSize: 12, fontWeight: 600, cursor: "pointer",
                color: "#dc2626", display: "flex", alignItems: "center", gap: 6,
                transition: "all 0.15s",
              }}>
              <Trash2 size={13} strokeWidth={2.5} />
              Clear History
            </button>

            <button
              onClick={() => run("inject-all", async () => {
                await postDetection("fall", 0.94);
                await postSensor({ gas_raw: 950, temperature_c: 44, humidity_pct: 28 });
              })}
              style={{
                padding: "7px 14px", borderRadius: 8,
                border: "1px solid #c7d2fe",
                background: "#eef2ff",
                fontSize: 12, fontWeight: 600, cursor: "pointer",
                color: "#4f46e5", display: "flex", alignItems: "center", gap: 6,
              }}>
              <Zap size={13} strokeWidth={2.5} />
              Trigger Emergency
            </button>
          </div>
        </div>
      </div>

      {msg && (
        <div style={{
          borderTop: "1px solid #f1f5f9", padding: "10px 24px",
          fontSize: 12, fontWeight: 600,
          color: msg.startsWith("Done") ? "#16a34a" : "#dc2626",
          background: msg.startsWith("Done") ? "#f0fdf4" : "#fef2f2",
          fontFamily: "'JetBrains Mono',monospace",
        }}>{msg.startsWith("Done") ? "✓" : "✗"} {msg}</div>
      )}
    </div>
  );
}
