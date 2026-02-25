/**
 * Shared Recharts styling — single source of truth.
 * Uses dedicated --tooltip-* CSS vars (defined in globals.css) for sufficient
 * contrast against the dark instrument-panel background.
 */
export const TOOLTIP_STYLE: React.CSSProperties = {
  background: "hsl(var(--tooltip-bg))",
  border: "1px solid hsl(var(--tooltip-border))",
  borderRadius: 4,
  fontSize: 11,
  color: "hsl(var(--text-primary))",
};

/** Pass as wrapperStyle to every Recharts <Tooltip> to suppress default box-shadow. */
export const TOOLTIP_WRAPPER_STYLE: React.CSSProperties = { boxShadow: "none" };

/** Shared tick font size for all chart axes (SVG attribute, not CSS class). */
export const CHART_AXIS_FONT_SIZE = 10;

/** Shared axis label style for Recharts label props. */
export const CHART_LABEL_STYLE: React.CSSProperties = {
  fill: "hsl(var(--text-secondary))",
  fontSize: CHART_AXIS_FONT_SIZE,
};
