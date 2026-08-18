// ── Shared domain types ──────────────────────────────────────────────────

export interface SensorReading {
  node_id: string;
  gas_raw: number;
  temperature_c: number;
  humidity_pct: number;
  received_at: string;
}

export interface Detection {
  violation_type: ViolationType;
  confidence: number;
  received_at: string;
}

export interface Alert {
  reason: string;
  risk_score: number;
  triggered_at: string;
}

export interface RiskData {
  risk_score: number;
  alert: boolean;
  n_sensors: number;
  n_detections: number;
}

export type ViolationType =
  | "no_helmet"
  | "no_vest"
  | "no_mask"
  | "fall"
  | "proximity"
  | "person_detected"
  | string;

// ── WebSocket message shapes ─────────────────────────────────────────────

export type WsMessage =
  | { type: "snapshot"; data: { sensor: SensorReading | null; alerts: Alert[]; detections: Detection[] } }
  | { type: "sensor";    data: SensorReading }
  | { type: "detection"; data: Detection }
  | { type: "alert";     data: Alert }
  | { type: "risk";      data: RiskData & { source: string } }
  | { type: "ping" };
