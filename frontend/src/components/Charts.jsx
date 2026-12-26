import React, { useState } from "react";
import { formatExactValue, formatMetricLabel, formatValue } from "../format";

const PALETTE = ["#1d4ed8", "#047857", "#d97706", "#6d28d9", "#be123c"];

function niceTickLabel(val, unit) {
  if (unit === "percent") return `${val.toFixed(0)}%`;
  if (unit === "ratio") return `${val.toFixed(1)}x`;
  const abs = Math.abs(val);
  if (abs >= 1e9) return `$${(val / 1e9).toFixed(0)}B`;
  if (abs >= 1e6) return `$${(val / 1e6).toFixed(0)}M`;
  return `$${val.toFixed(0)}`;
}

export function MultiYearLineChart({ rows, tickers, years, metric }) {
  const [hovered, setHovered] = useState(null);
  const matching = rows.filter((r) => r.metric === metric && r.status === "ok" && r.value !== null);
  const unit = matching[0]?.unit || "USD";

  if (!matching.length || !years.length) {
    return <div className="empty-chart">No verified numeric series available for {formatMetricLabel(metric)}.</div>;
  }

  const values = matching.map((r) => Number(r.value));
  let minVal = Math.min(0, ...values);
  let maxVal = Math.max(...values);
  if (minVal === maxVal) {
    minVal -= 1;
    maxVal += 1;
  } else {
    const pad = (maxVal - minVal) * 0.12;
    maxVal += pad;
    if (minVal < 0) minVal -= pad;
  }

  const W = 540;
  const H = 250;
  const padL = 62;
  const padR = 24;
  const padT = 20;
  const padB = 34;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const xFor = (idx) =>
    years.length === 1 ? padL + innerW / 2 : padL + (idx / (years.length - 1)) * innerW;
  const yFor = (val) => padT + innerH - ((val - minVal) / (maxVal - minVal)) * innerH;
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => minVal + t * (maxVal - minVal));

  return (
    <div className="chart-wrap">
      <div className="chart-legend">
        {tickers.map((t, i) => (
          <span key={t} className="legend-item">
            <span className="legend-dot" style={{ background: PALETTE[i % PALETTE.length] }} />
            {t}
          </span>
        ))}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-label={`${formatMetricLabel(metric)} multi-year trend`}>
        {yTicks.map((tv, idx) => {
          const y = yFor(tv);
          return (
            <g key={idx}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} className="chart-grid" />
              <text x={padL - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                {niceTickLabel(tv, unit)}
              </text>
            </g>
          );
        })}
        {years.map((yr, idx) => (
          <text key={yr} x={xFor(idx)} y={H - 10} textAnchor="middle" className="chart-axis-text">
            FY{yr}
          </text>
        ))}

        {tickers.map((t, ti) => {
          const color = PALETTE[ti % PALETTE.length];
          const pts = years
            .map((yr, yi) => {
              const row = matching.find((r) => r.ticker === t && r.fiscal_year === yr);
              return row ? { x: xFor(yi), y: yFor(Number(row.value)), row } : null;
            })
            .filter(Boolean);
          if (!pts.length) return null;
          const d = pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
          return (
            <g key={t}>
              {pts.length > 1 && <path d={d} fill="none" stroke={color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />}
              {pts.map((p) => {
                const isActive = hovered?.ticker === t && hovered?.fiscal_year === p.row.fiscal_year;
                return (
                  <circle
                    key={`${t}-${p.row.fiscal_year}`}
                    cx={p.x}
                    cy={p.y}
                    r={isActive ? 6 : 4.2}
                    fill={isActive ? color : "#ffffff"}
                    stroke={color}
                    strokeWidth="2.5"
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHovered(p.row)}
                    onMouseLeave={() => setHovered(null)}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
      <div className="chart-caption">
        {hovered
          ? `${hovered.ticker} FY${hovered.fiscal_year}: ${formatValue(hovered.value, hovered.unit)} (${formatExactValue(hovered.value, hovered.unit)})`
          : `Hover any data point to inspect exact SEC XBRL figure for ${formatMetricLabel(metric)}.`}
      </div>
    </div>
  );
}

export function ComparisonBarChart({ rows, tickers, years, metric }) {
  const [hovered, setHovered] = useState(null);
  const matching = rows.filter((r) => r.metric === metric && r.status === "ok" && r.value !== null);
  const unit = matching[0]?.unit || "USD";

  if (!matching.length || !tickers.length) {
    return <div className="empty-chart">No verified peer comparison values for {formatMetricLabel(metric)}.</div>;
  }

  const values = matching.map((r) => Number(r.value));
  const minVal = Math.min(0, ...values);
  const maxVal = Math.max(0, ...values) * 1.12 || 1;

  const W = 540;
  const H = 250;
  const padL = 62;
  const padR = 16;
  const padT = 20;
  const padB = 34;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const yFor = (val) => padT + innerH - ((val - minVal) / (maxVal - minVal || 1)) * innerH;
  const zeroY = yFor(0);
  const groupW = innerW / tickers.length;
  const barW = Math.min(28, (groupW * 0.72) / Math.max(1, years.length));
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => minVal + t * (maxVal - minVal));

  return (
    <div className="chart-wrap">
      <div className="chart-legend">
        {years.map((yr, i) => (
          <span key={yr} className="legend-item">
            <span className="legend-dot" style={{ background: PALETTE[i % PALETTE.length] }} />
            FY{yr}
          </span>
        ))}
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-label={`${formatMetricLabel(metric)} company comparison`}>
        {yTicks.map((tv, idx) => {
          const y = yFor(tv);
          return (
            <g key={idx}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} className="chart-grid" />
              <text x={padL - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                {niceTickLabel(tv, unit)}
              </text>
            </g>
          );
        })}
        <line x1={padL} y1={zeroY} x2={W - padR} y2={zeroY} stroke="#94a3b8" strokeWidth="1" />

        {tickers.map((t, ti) => {
          const centerX = padL + groupW * (ti + 0.5);
          const totalBarsW = years.length * barW + Math.max(0, years.length - 1) * 4;
          const startX = centerX - totalBarsW / 2;
          return (
            <g key={t}>
              <text x={centerX} y={H - 10} textAnchor="middle" className="chart-axis-text">
                {t}
              </text>
              {years.map((yr, yi) => {
                const row = matching.find((r) => r.ticker === t && r.fiscal_year === yr);
                if (!row) return null;
                const val = Number(row.value);
                const valY = yFor(val);
                const y = val >= 0 ? valY : zeroY;
                const h = Math.max(2, Math.abs(zeroY - valY));
                const x = startX + yi * (barW + 4);
                const color = PALETTE[yi % PALETTE.length];
                return (
                  <rect
                    key={`${t}-${yr}`}
                    x={x}
                    y={y}
                    width={barW}
                    height={h}
                    rx="3"
                    fill={color}
                    opacity={hovered && (hovered.ticker !== t || hovered.fiscal_year !== yr) ? 0.45 : 0.92}
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHovered(row)}
                    onMouseLeave={() => setHovered(null)}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
      <div className="chart-caption">
        {hovered
          ? `${hovered.ticker} FY${hovered.fiscal_year}: ${formatValue(hovered.value, hovered.unit)} (${formatExactValue(hovered.value, hovered.unit)})`
          : `Side-by-side peer comparison across ${tickers.join(", ")}.`}
      </div>
    </div>
  );
}
