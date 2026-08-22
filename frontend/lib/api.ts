import { API_BASE } from "./constants";
import type { SensorReading, Detection, Alert, RiskData } from "./types";

async function req<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...opts,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

// ── GET ─────────────────────────────────────────────────────────────────
export const getLatestSensor  = () => req<SensorReading>("/sensors/latest");
export const getRecentSensors = (limit = 30) => req<SensorReading[]>(`/sensors/recent?limit=${limit}`);
export const getAlerts        = (limit = 20) => req<Alert[]>(`/alerts?limit=${limit}`);
export const getDetections    = (limit = 20) => req<Detection[]>(`/detections/recent?limit=${limit}`);
export const getRisk          = () => req<RiskData>("/risk/latest");
