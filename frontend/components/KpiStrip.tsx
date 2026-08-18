"use client";
import { Wind, Thermometer, Droplets, Bell, ScanEye, Activity } from "lucide-react";

interface Props {
  riskScore: number; gas: number | null;
  temp: number | null; humidity: number | null;
  alertCount: number; detectionCount: number;
}

function Card({ icon: Icon, value, unit, label, accent, trend, trendColor }: {
  icon: any; value: string; unit?: string; label: string;
  accent: string; trend?: string; trendColor?: string;
}) {
  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 16, padding: "20px 22px",
      minWidth: 160, flex: "1 1 160px",
      position: "relative", overflow: "hidden",
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
      transition: "box-shadow 0.2s",
    }}>
      <div style={{
        position: "absolute", top: 0, left: 0, right: 0,
        height: 3, background: accent, borderRadius: "16px 16px 0 0",
      }} />
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div style={{
          width: 36, height: 36, borderRadius: 10,
          background: `${accent}15`,
          display: "flex", alignItems: "center", justifyContent: "center",
        }}>
          <Icon size={18} color={accent} strokeWidth={2} />
        </div>
        {trend && (
          <span style={{
            fontSize: 10, fontWeight: 700, letterSpacing: "0.4px",
            padding: "3px 8px", borderRadius: 6,
            background: `${trendColor || accent}15`,
            color: trendColor || accent,
          }}>{trend}</span>
        )}
      </div>
      <div style={{ marginTop: 14 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 4 }}>
          <span style={{
            fontSize: 28, fontWeight: 800, color: "#0f172a",
            fontFamily: "'JetBrains Mono',monospace", letterSpacing: "-1px",
          }}>{value}</span>
          {unit && <span style={{ fontSize: 12, color: "#94a3b8", fontWeight: 500 }}>{unit}</span>}
        </div>
        <div style={{ fontSize: 12, color: "#94a3b8", fontWeight: 500, marginTop: 2 }}>{label}</div>
      </div>
    </div>
  );
}

export function KpiStrip({ riskScore, gas, temp, humidity, alertCount, detectionCount }: Props) {
  const rc = riskScore < 0.3 ? "#16a34a" : riskScore < 0.7 ? "#d97706" : "#dc2626";
  const rl = riskScore < 0.3 ? "SAFE"    : riskScore < 0.7 ? "CAUTION" : "DANGER";

  const gc = !gas || gas < 500 ? "#16a34a" : gas < 800 ? "#d97706" : "#dc2626";
  const tc = !temp || temp < 35 ? "#16a34a" : temp < 42 ? "#d97706" : "#dc2626";

  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 12, padding: "20px 32px" }}>
      <Card icon={Activity}    value={riskScore.toFixed(2)} label="Risk Score"    accent={rc} trend={rl} trendColor={rc} />
      <Card icon={Wind}        value={gas  != null ? String(gas)         : "—"} unit="ppm" label="Gas Level"    accent={gc} />
      <Card icon={Thermometer} value={temp != null ? temp.toFixed(1)     : "—"} unit="°C"  label="Temperature"  accent={tc} />
      <Card icon={Droplets}    value={humidity != null ? humidity.toFixed(1) : "—"} unit="%" label="Humidity"   accent="#0ea5e9" />
      <Card icon={Bell}        value={String(alertCount)}     label="Alerts"     accent={alertCount > 0 ? "#dc2626" : "#94a3b8"} trend={alertCount > 0 ? "ACTIVE" : undefined} trendColor="#dc2626" />
      <Card icon={ScanEye}     value={String(detectionCount)} label="Detections" accent="#7c3aed" />
    </div>
  );
}
