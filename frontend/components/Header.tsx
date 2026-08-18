"use client";
import { useEffect, useState } from "react";
import { Zap, Cpu, Radio, Eye, Clock, ShieldCheck, AlertTriangle, ShieldAlert } from "lucide-react";

interface Props {
  riskScore: number;
  backendOnline: boolean;
  sensorsOnline: boolean;
  visionOnline: boolean;
}

export function Header({ riskScore, backendOnline, sensorsOnline, visionOnline }: Props) {
  const [time, setTime] = useState("");
  useEffect(() => {
    const t = () => setTime(new Date().toLocaleTimeString("en-US", { hour12: false }));
    t();
    const id = setInterval(t, 1000);
    return () => clearInterval(id);
  }, []);

  const level   = riskScore < 0.3 ? "safe" : riskScore < 0.7 ? "warn" : "danger";
  const cfg = {
    safe:   { label: "All Systems Normal",  color: "#16a34a", bg: "#f0fdf4", border: "#bbf7d0", Icon: ShieldCheck   },
    warn:   { label: "Elevated Risk",        color: "#d97706", bg: "#fffbeb", border: "#fde68a", Icon: AlertTriangle },
    danger: { label: "Critical Alert",       color: "#dc2626", bg: "#fef2f2", border: "#fecaca", Icon: ShieldAlert   },
  }[level];

  return (
    <header style={{
      position: "sticky", top: 0, zIndex: 100,
      background: "rgba(255,255,255,0.9)",
      backdropFilter: "blur(20px)",
      borderBottom: "1px solid #e2e8f0",
      padding: "0 32px", height: 64,
      display: "flex", alignItems: "center", justifyContent: "space-between",
      boxShadow: "0 1px 3px rgba(0,0,0,0.06)",
    }}>
      {/* Brand */}
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{
          width: 38, height: 38,
          background: "linear-gradient(135deg,#6366f1,#8b5cf6)",
          borderRadius: 10, display: "flex", alignItems: "center", justifyContent: "center",
          boxShadow: "0 4px 12px rgba(99,102,241,0.3)",
        }}>
          <Zap size={20} color="#fff" strokeWidth={2.5} />
        </div>
        <div>
          <div style={{ fontWeight: 800, fontSize: 16, color: "#0f172a", letterSpacing: "-0.4px" }}>SafetyIQ</div>
          <div style={{ fontSize: 11, color: "#94a3b8", fontWeight: 500 }}>Industrial Monitor</div>
        </div>
      </div>

      {/* Status badge */}
      <div style={{
        display: "flex", alignItems: "center", gap: 8,
        background: cfg.bg, border: `1px solid ${cfg.border}`,
        borderRadius: 99, padding: "8px 18px",
      }}>
        <div style={{ position: "relative", width: 10, height: 10 }}>
          <div style={{ position: "absolute", inset: 0, background: cfg.color, borderRadius: "50%" }} />
          <div className="animate-pulse-ring" style={{
            position: "absolute", inset: 0,
            background: cfg.color, borderRadius: "50%",
          }} />
        </div>
        <cfg.Icon size={14} color={cfg.color} strokeWidth={2.5} />
        <span style={{ fontSize: 12, fontWeight: 700, color: cfg.color, letterSpacing: "0.3px" }}>
          {cfg.label}
        </span>
      </div>

      {/* Right */}
      <div style={{ display: "flex", alignItems: "center", gap: 28 }}>
        <div style={{ display: "flex", gap: 20 }}>
          {[
            { label: "API",     on: backendOnline, Icon: Cpu   },
            { label: "Sensors", on: sensorsOnline, Icon: Radio },
            { label: "Vision",  on: visionOnline,  Icon: Eye   },
          ].map(({ label, on, Icon }) => (
            <div key={label} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <div style={{
                width: 28, height: 28, borderRadius: 7,
                background: on ? "#f0fdf4" : "#f8fafc",
                border: `1px solid ${on ? "#bbf7d0" : "#e2e8f0"}`,
                display: "flex", alignItems: "center", justifyContent: "center",
              }}>
                <Icon size={14} color={on ? "#16a34a" : "#94a3b8"} strokeWidth={2} />
              </div>
              <span style={{ fontSize: 12, fontWeight: 600, color: on ? "#16a34a" : "#94a3b8" }}>{label}</span>
            </div>
          ))}
        </div>

        <div style={{
          display: "flex", alignItems: "center", gap: 7,
          background: "#f1f5f9", borderRadius: 8, padding: "6px 12px",
          border: "1px solid #e2e8f0",
        }}>
          <Clock size={13} color="#64748b" />
          <span style={{
            fontFamily: "'JetBrains Mono',monospace",
            fontSize: 13, fontWeight: 600, color: "#334155",
          }}>{time}</span>
        </div>
      </div>
    </header>
  );
}
