/**
 * Formatting helpers for USD XBRL facts, percentages, ratios, latencies, and CSV export.
 */

export const METRIC_LABELS = {
  revenue: "Revenue",
  operating_income: "Operating Income",
  net_income: "Net Income",
  assets: "Total Assets",
  current_assets: "Current Assets",
  current_liabilities: "Current Liabilities",
  total_liabilities: "Total Liabilities",
  operating_cash_flow: "Operating Cash Flow",
  cash_and_equivalents: "Cash & Equivalents",
  revenue_growth_pct: "Revenue Growth (%)",
  operating_margin_pct: "Operating Margin (%)",
  net_margin_pct: "Net Margin (%)",
  current_ratio: "Current Ratio (x)",
  operating_cash_flow_margin_pct: "OCF Margin (%)",
};

export function formatMetricLabel(metric) {
  return METRIC_LABELS[metric] || metric.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function formatValue(value, unit = "USD") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "N/A";
  }
  const num = Number(value);
  if (unit === "percent") {
    return `${num.toFixed(2)}%`;
  }
  if (unit === "ratio") {
    return `${num.toFixed(2)}x`;
  }
  const abs = Math.abs(num);
  const sign = num < 0 ? "-" : "";
  if (abs >= 1e9) {
    return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  }
  if (abs >= 1e6) {
    return `${sign}$${(abs / 1e6).toFixed(2)}M`;
  }
  if (abs >= 1e3) {
    return `${sign}$${(abs / 1e3).toFixed(1)}K`;
  }
  return `${sign}$${abs.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

export function formatExactValue(value, unit = "USD") {
  if (value === null || value === undefined) return "Unavailable";
  const num = Number(value);
  if (unit === "percent") return `${num.toFixed(4)}%`;
  if (unit === "ratio") return `${num.toFixed(4)}x`;
  return `$${num.toLocaleString()}`;
}

export function formatLatency(ms) {
  if (ms === null || ms === undefined) return "—";
  const n = Number(ms);
  if (n >= 1000) return `${(n / 1000).toFixed(2)}s`;
  return `${Math.round(n)}ms`;
}

export function formatPct(val) {
  if (val === null || val === undefined) return "—";
  return `${(Number(val) * 100).toFixed(1)}%`;
}

export function statusBadgeMeta(status) {
  switch (status) {
    case "answered":
      return { label: "Answered", tone: "success" };
    case "partial":
      return { label: "Partial Evidence", tone: "warning" };
    case "clarification_needed":
      return { label: "Clarification Needed", tone: "info" };
    case "unsupported":
      return { label: "Unsupported Scope", tone: "danger" };
    case "insufficient_evidence":
      return { label: "Insufficient Evidence", tone: "danger" };
    default:
      return { label: status || "Unknown", tone: "neutral" };
  }
}

export function serializeRowsCsv(rows, provenance = {}) {
  const headers = ["snapshot", "dataset_kind", "ticker", "fiscal_year", "metric", "value", "unit", "status", "period_end", "tag", "reason"];
  const escape = (v) => {
    const s = v === null || v === undefined ? "" : String(v);
    return `"${s.replace(/"/g, '""')}"`;
  };
  const lines = [headers.join(",")];
  for (const row of rows) {
    const record = { ...row, snapshot: provenance.snapshot || "unknown", dataset_kind: provenance.kind || "unknown" };
    lines.push(headers.map((h) => escape(record[h])).join(","));
  }
  return lines.join("\n");
}

export function downloadRowsCsv(rows, filename = "finsight-analytics.csv", provenance = {}) {
  const blob = new Blob([serializeRowsCsv(rows, provenance)], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
