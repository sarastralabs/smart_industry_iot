"use client";
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend,
} from "recharts";
import type { SensorReading } from "@/lib/types";

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 12, padding: "10px 14px",
      boxShadow: "0 4px 20px rgba(0,0,0,0.08)", fontSize: 12,
    }}>
      <div style={{ color: "#64748b", marginBottom: 8, fontWeight: 600 }}>{label}</div>
      {payload.map((p: any) => (
        <div key={p.name} style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: p.color }} />
          <span style={{ color: "#64748b" }}>{p.name}</span>
          <span style={{ color: "#0f172a", fontWeight: 700, fontFamily: "'JetBrains Mono',monospace" }}>
            {typeof p.value === "number" ? p.value.toFixed(1) : p.value}
          </span>
        </div>
      ))}
    </div>
  );
}

export function SensorChart({ data }: { data: SensorReading[] }) {
  const chartData = [...data].slice(-30).map((s) => ({
    time: new Date(s.received_at.endsWith("Z") ? s.received_at : s.received_at + "Z")
      .toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false }),
    "Gas (ppm)":   s.gas_raw,
    "Temp (°C)":   s.temperature_c,
    "Humidity (%)": s.humidity_pct,
  }));

  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 20, padding: 24,
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div>
          <div style={{ fontSize: 15, fontWeight: 700, color: "#0f172a" }}>Sensor History</div>
          <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 2 }}>Last 30 readings</div>
        </div>
        <div style={{
          display: "flex", alignItems: "center", gap: 6,
          background: "#fef2f2", border: "1px solid #fecaca",
          borderRadius: 8, padding: "4px 10px",
        }}>
          <div style={{ width: 6, height: 6, borderRadius: "50%", background: "#ef4444" }} />
          <span style={{ fontSize: 11, fontWeight: 700, color: "#dc2626", letterSpacing: "0.5px" }}>LIVE</span>
        </div>
      </div>

      <div style={{ height: 230 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 5, right: 0, left: -20, bottom: 0 }}>
            <defs>
              {[
                { id: "gas",  color: "#ef4444" },
                { id: "temp", color: "#f59e0b" },
                { id: "hum",  color: "#0ea5e9" },
              ].map(({ id, color }) => (
                <linearGradient key={id} id={`g${id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor={color} stopOpacity={0.15} />
                  <stop offset="95%" stopColor={color} stopOpacity={0}    />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis dataKey="time" tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
            <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: 12, color: "#64748b" }} iconType="circle" iconSize={8} />
            <Area type="monotone" dataKey="Gas (ppm)"    stroke="#ef4444" strokeWidth={2} fill="url(#ggas)"  dot={false} />
            <Area type="monotone" dataKey="Temp (°C)"    stroke="#f59e0b" strokeWidth={2} fill="url(#gtemp)" dot={false} />
            <Area type="monotone" dataKey="Humidity (%)" stroke="#0ea5e9" strokeWidth={2} fill="url(#ghum)"  dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
