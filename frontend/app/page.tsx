"use client";
import { useCallback, useEffect, useState } from "react";
import { Header }          from "@/components/Header";
import { KpiStrip }        from "@/components/KpiStrip";
import { RiskGauge }       from "@/components/RiskGauge";
import { SensorChart }     from "@/components/SensorChart";
import { ViolationFeed }   from "@/components/ViolationFeed";
import { AlertLog }        from "@/components/AlertLog";
import { useWebSocket }    from "@/lib/hooks/useWebSocket";
import type { SensorReading, Detection, Alert, WsMessage } from "@/lib/types";

const TTL_MS = 3 * 60 * 1000;

function stillFresh(iso?: string) {
  if (!iso) return false;
  const t = new Date(iso.endsWith("Z") ? iso : iso + "Z").getTime();
  return Date.now() - t < TTL_MS;
}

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
        const { sensor, vision_online, sensors_online } = msg.data;
        if (sensor) { setLatestSensor(sensor); setSensorHistory(p => [...p, sensor].slice(-30)); }
        if (typeof vision_online === "boolean") setVisionOnline(vision_online);
        if (typeof sensors_online === "boolean") setSensorsOnline(sensors_online);
        break;
      }
      case "status":
        setVisionOnline(msg.data.vision_online);
        setSensorsOnline(msg.data.sensors_online);
        break;
      case "sensor":    setLatestSensor(msg.data); setSensorHistory(p => [...p, msg.data].filter(s => stillFresh(s.received_at)).slice(-30)); setSensorsOnline(true); break;
      case "detection": setDetections(p => [msg.data, ...p].filter(d => stillFresh(d.received_at)).slice(0, 50)); setVisionOnline(true); break;
      case "alert":     setAlerts(p => [msg.data, ...p].filter(a => stillFresh(a.triggered_at)).slice(0, 30)); break;
      case "risk":      setRiskScore(msg.data.risk_score); break;
      case "cleanup":
        setDetections(p => p.filter(d => stillFresh(d.received_at)));
        setAlerts(p => p.filter(a => stillFresh(a.triggered_at)));
        setSensorHistory(p => p.filter(s => stillFresh(s.received_at)));
        break;
    }
  }, []);

  useEffect(() => {
    const id = setInterval(() => {
      setDetections(p => p.filter(d => stillFresh(d.received_at)));
      setAlerts(p => p.filter(a => stillFresh(a.triggered_at)));
      setSensorHistory(p => p.filter(s => stillFresh(s.received_at)));
    }, 10000);
    return () => clearInterval(id);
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
