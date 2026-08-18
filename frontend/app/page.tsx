"use client";
import { useCallback, useEffect, useState } from "react";
import { Header }          from "@/components/Header";
import { KpiStrip }        from "@/components/KpiStrip";
import { RiskGauge }       from "@/components/RiskGauge";
import { SensorChart }     from "@/components/SensorChart";
import { ViolationFeed }   from "@/components/ViolationFeed";
import { AlertLog }        from "@/components/AlertLog";
import { SimulationPanel } from "@/components/SimulationPanel";
import { useWebSocket }    from "@/lib/hooks/useWebSocket";
import type { SensorReading, Detection, Alert, WsMessage } from "@/lib/types";

export default function Page() {
  const [riskScore,     setRiskScore]     = useState(0);
  const [sensorHistory, setSensorHistory] = useState<SensorReading[]>([]);
  const [detections,    setDetections]    = useState<Detection[]>([]);
  const [alerts,        setAlerts]        = useState<Alert[]>([]);
  const [latestSensor,  setLatestSensor]  = useState<SensorReading | null>(null);
  const [backendOnline, setBackendOnline] = useState(false);
  const [sensorsOnline, setSensorsOnline] = useState(false);
  const [visionOnline,  setVisionOnline]  = useState(false);

  const onMsg = useCallback((msg: WsMessage) => {
    switch (msg.type) {
      case "snapshot": {
        const { sensor, alerts: a, detections: d } = msg.data;
        if (sensor) { setLatestSensor(sensor); setSensorHistory(p => [...p, sensor].slice(-30)); setSensorsOnline(true); }
        setAlerts(a); setDetections(d);
        if (d.length) setVisionOnline(true);
        break;
      }
      case "sensor":    setLatestSensor(msg.data); setSensorHistory(p => [...p, msg.data].slice(-30)); setSensorsOnline(true); break;
      case "detection": setDetections(p => [msg.data, ...p].slice(0, 50)); setVisionOnline(true); break;
      case "alert":     setAlerts(p => [msg.data, ...p].slice(0, 30)); break;
      case "risk":      setRiskScore(msg.data.risk_score); break;
    }
  }, []);

  const { connected } = useWebSocket(onMsg);
  useEffect(() => setBackendOnline(connected), [connected]);

  return (
    <div style={{ minHeight: "100vh", background: "#f8fafc" }}>
      <Header
        riskScore={riskScore}
        backendOnline={backendOnline}
        sensorsOnline={sensorsOnline}
        visionOnline={visionOnline}
      />

      <KpiStrip
        riskScore={riskScore}
        gas={latestSensor?.gas_raw ?? null}
        temp={latestSensor?.temperature_c ?? null}
        humidity={latestSensor?.humidity_pct ?? null}
        alertCount={alerts.length}
        detectionCount={detections.length}
      />

      <div style={{
        display: "grid",
        gridTemplateColumns: "300px 1fr 320px",
        gap: 16,
        padding: "0 32px 32px",
      }}>
        {/* Left */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <RiskGauge score={riskScore} />
        </div>

        {/* Center */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <SensorChart data={sensorHistory} />
          <SimulationPanel />
        </div>

        {/* Right */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <ViolationFeed detections={detections} />
          <AlertLog alerts={alerts} />
        </div>
      </div>
    </div>
  );
}
