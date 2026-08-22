"use client";
import { HardHat, Shirt, VenetianMask, UserRound, TriangleAlert, MapPinOff } from "lucide-react";
import type { Detection } from "@/lib/types";
import { API_BASE } from "@/lib/constants";

function fmt(iso: string) {
  return new Date(iso.endsWith("Z") ? iso : iso + "Z")
    .toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

const VMAP: Record<string, { label: string; Icon: any; color: string; bg: string; border: string }> = {
  no_helmet:       { label: "No Helmet",        Icon: HardHat,       color: "#dc2626", bg: "#fef2f2", border: "#fecaca" },
  no_vest:         { label: "No Safety Vest",   Icon: Shirt,         color: "#d97706", bg: "#fffbeb", border: "#fde68a" },
  no_mask:         { label: "No Mask",          Icon: VenetianMask,  color: "#7c3aed", bg: "#faf5ff", border: "#e9d5ff" },
  fall:            { label: "Fall Detected",    Icon: TriangleAlert, color: "#dc2626", bg: "#fef2f2", border: "#fecaca" },
  proximity:       { label: "Proximity Alert",  Icon: MapPinOff,     color: "#d97706", bg: "#fffbeb", border: "#fde68a" },
  person_detected: { label: "Person Detected",  Icon: UserRound,     color: "#0369a1", bg: "#f0f9ff", border: "#bae6fd" },
};

const FALLBACK = { label: "Violation", Icon: TriangleAlert, color: "#d97706", bg: "#fffbeb", border: "#fde68a" };

export function ViolationFeed({ detections }: { detections: Detection[] }) {
  return (
    <div style={{
      background: "#fff", border: "1px solid #e2e8f0",
      borderRadius: 20, padding: 20,
      display: "flex", flexDirection: "column", height: 360,
      boxShadow: "0 1px 4px rgba(0,0,0,0.04)",
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <span style={{ fontSize: 14, fontWeight: 700, color: "#0f172a" }}>Violations</span>
        <div style={{
          display: "flex", alignItems: "center", gap: 6,
          background: "#fef2f2", border: "1px solid #fecaca",
          borderRadius: 7, padding: "3px 10px",
        }}>
          <div style={{ width: 6, height: 6, borderRadius: "50%", background: "#ef4444" }} />
          <span style={{ fontSize: 11, fontWeight: 700, color: "#dc2626" }}>LIVE</span>
        </div>
      </div>

      <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}
        className="scrollbar-thin">
        {detections.length === 0 ? (
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 10 }}>
            <div style={{
              width: 48, height: 48, borderRadius: 14,
              background: "#f0fdf4", border: "1px solid #bbf7d0",
              display: "flex", alignItems: "center", justifyContent: "center",
            }}>
              <HardHat size={24} color="#16a34a" />
            </div>
            <span style={{ fontSize: 13, color: "#64748b", fontWeight: 500 }}>No violations detected</span>
          </div>
        ) : detections.slice(0, 30).map((d, i) => {
          const m = VMAP[d.violation_type] || FALLBACK;
          const img = d.image_url
            ? (d.image_url.startsWith("http") ? d.image_url : `${API_BASE}${d.image_url}`)
            : null;
          return (
            <div key={i} className="animate-slide-up" style={{
              background: m.bg, border: `1px solid ${m.border}`,
              borderRadius: 12, padding: "10px 14px",
              display: "flex", alignItems: "center", gap: 12,
            }}>
              {img ? (
                <a href={img} target="_blank" rel="noreferrer" style={{ flexShrink: 0 }}>
                  <img
                    src={img}
                    alt={m.label}
                    style={{
                      width: 64, height: 48, objectFit: "cover",
                      borderRadius: 8, border: `1px solid ${m.border}`,
                      background: "#fff",
                    }}
                  />
                </a>
              ) : (
                <div style={{
                  width: 34, height: 34, borderRadius: 9,
                  background: "#fff", border: `1px solid ${m.border}`,
                  display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
                }}>
                  <m.Icon size={17} color={m.color} strokeWidth={2} />
                </div>
              )}
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 600, color: "#0f172a" }}>{m.label}</div>
                <div style={{ fontSize: 11, color: "#94a3b8", marginTop: 2 }}>
                  Confidence: <span style={{ color: "#334155", fontFamily: "'JetBrains Mono',monospace", fontWeight: 600 }}>
                    {(d.confidence * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
              <span style={{ fontSize: 10, color: "#94a3b8", fontFamily: "'JetBrains Mono',monospace", flexShrink: 0 }}>
                {fmt(d.received_at)}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
