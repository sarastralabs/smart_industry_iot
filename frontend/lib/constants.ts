export const API_BASE  = "http://localhost:8000";
export const WS_URL    = "ws://localhost:8000/ws";

export const VIOLATION_META: Record<
  string,
  { label: string; icon: string; severity: "danger" | "warn" | "info" }
> = {
  no_helmet:       { label: "No Helmet",           icon: "⛑️",  severity: "danger" },
  no_vest:         { label: "No Safety Vest",      icon: "🦺",  severity: "warn"   },
  no_mask:         { label: "No Mask",             icon: "😷",  severity: "warn"   },
  fall:            { label: "Fall Detected",       icon: "🚨",  severity: "danger" },
  proximity:       { label: "Proximity Violation", icon: "⚠️",  severity: "warn"   },
  person_detected: { label: "Person Detected",     icon: "👤",  severity: "info"   },
};

export const SENSOR_THRESHOLDS = {
  gas:  { warn: 500, danger: 800 },
  temp: { warn: 35,  danger: 42  },
};

export const RISK_THRESHOLD = 0.7;

export const DONUT_COLORS = {
  no_helmet:  "#ef4444",
  no_vest:    "#f59e0b",
  no_mask:    "#6366f1",
  fall:       "#ec4899",
  proximity:  "#14b8a6",
};
