import type React from "react";

/**
 * Stripe / Vercel Analytics inspired dark-glass floating tooltip theme for Recharts.
 */
export const DARK_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "rgba(10, 22, 40, 0.94)",
  backdropFilter: "blur(10px)",
  borderRadius: "14px",
  border: "1px solid rgba(56, 189, 248, 0.28)",
  boxShadow: "0 18px 42px -12px rgba(10, 22, 40, 0.55)",
  padding: "10px 14px",
  fontSize: "12px",
  color: "#f8fafc",
};

export const DARK_TOOLTIP_LABEL_STYLE: React.CSSProperties = {
  color: "#94a3b8",
  fontWeight: 600,
  fontSize: "11px",
  marginBottom: "4px",
};

export const DARK_TOOLTIP_ITEM_STYLE: React.CSSProperties = {
  color: "#f8fafc",
  fontWeight: 600,
  padding: "1px 0",
};
