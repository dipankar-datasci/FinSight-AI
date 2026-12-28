import React, { useId, useState } from "react";
import { formatExactValue, formatMetricLabel, formatValue } from "../format";

const PALETTE = ["#14d97e", "#0fe3f2", "#8b8cf2", "#f59e0b", "#fb7185"];
const PIE_PALETTE = ["#2b85f5", "#14d97e", "#8b5cf6", "#0fe3f2", "#f59e0b"];

function niceTickLabel(val, unit) {
  if (unit === "percent") return `${val.toFixed(0)}%`;
  if (unit === "ratio") return `${val.toFixed(1)}x`;
  const abs = Math.abs(val);
  if (abs >= 1e9) return `$${(val / 1e9).toFixed(0)}B`;
  if (abs >= 1e6) return `$${(val / 1e6).toFixed(0)}M`;
  return `$${val.toFixed(0)}`;
}

export function MultiYearLineChart({ rows, tickers, years, metric, showArea = true, lineColor = null }) {
  const [hovered, setHovered] = useState(null);
  const gradPrefix = useId().replace(/:/g, "");
  const matching = rows.filter((r) => r.metric === metric && r.status === "ok" && r.value !== null);
  const unit = matching[0]?.unit || "USD";

  if (!matching.length || !years.length) {
    return <div className="empty-chart">No verified numeric series available for {formatMetricLabel(metric)}.</div>;
  }

  const values = matching.map((r) => Number(r.value));
  let minVal = Math.min(...values);
  let maxVal = Math.max(...values);
  if (minVal === maxVal) {
    minVal -= 1;
    maxVal += 1;
  } else {
    const pad = (maxVal - minVal) * 0.14;
    maxVal += pad;
    minVal = Math.max(0, minVal - pad);
  }

  const W = 620;
  const H = 250;
  const padL = 58;
  const padR = 24;
  const padT = 18;
  const padB = 30;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;
  const baseY = padT + innerH;

  const xFor = (idx) =>
    years.length === 1 ? padL + innerW / 2 : padL + (idx / (years.length - 1)) * innerW;
  const yFor = (val) => padT + innerH - ((val - minVal) / (maxVal - minVal)) * innerH;
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => minVal + t * (maxVal - minVal));

  return (
    <div className="chart-wrap">
      {tickers.length > 1 && (
        <div className="chart-legend">
          {tickers.map((t, i) => (
            <span key={t} className="legend-item">
              <span className="legend-dot" style={{ background: lineColor || PALETTE[i % PALETTE.length] }} />
              {t}
            </span>
          ))}
        </div>
      )}

      {hovered && (
        <div className="chart-tooltip-box">
          <strong>{formatValue(hovered.value, hovered.unit)}</strong>
          <span>{hovered.ticker} · FY{hovered.fiscal_year} ({hovered.period_end || "period unavailable"})</span>
        </div>
      )}

      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-label={`${formatMetricLabel(metric)} multi-year trend`}>
        <defs>
          {tickers.map((t, ti) => {
            const color = lineColor || PALETTE[ti % PALETTE.length];
            return (
              <linearGradient key={t} id={`${gradPrefix}-area-${ti}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color} stopOpacity="0.34" />
                <stop offset="100%" stopColor={color} stopOpacity="0.02" />
              </linearGradient>
            );
          })}
        </defs>

        {yTicks.map((tv, idx) => {
          const y = yFor(tv);
          return (
            <g key={idx}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} className="chart-grid" strokeDasharray="3 3" />
              <text x={padL - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                {niceTickLabel(tv, unit)}
              </text>
            </g>
          );
        })}

        {years.map((yr, idx) => (
          <text key={yr} x={xFor(idx)} y={H - 8} textAnchor="middle" className="chart-axis-text">
            FY{yr}
          </text>
        ))}

        {hovered && (
          <line
            x1={hovered._x}
            y1={padT}
            x2={hovered._x}
            y2={baseY}
            stroke="rgba(255, 255, 255, 0.35)"
            strokeDasharray="3 3"
          />
        )}

        {tickers.map((t, ti) => {
          const color = lineColor || PALETTE[ti % PALETTE.length];
          const pts = years
            .map((yr, yi) => {
              const row = matching.find((r) => r.ticker === t && r.fiscal_year === yr);
              return row ? { x: xFor(yi), y: yFor(Number(row.value)), row } : null;
            })
            .filter(Boolean);
          if (!pts.length) return null;
          const d = pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
          const areaD =
            pts.length > 1
              ? `${d} L ${pts[pts.length - 1].x.toFixed(1)} ${baseY.toFixed(1)} L ${pts[0].x.toFixed(1)} ${baseY.toFixed(1)} Z`
              : null;
          return (
            <g key={t}>
              {showArea && areaD && tickers.length <= 2 && <path d={areaD} fill={`url(#${gradPrefix}-area-${ti})`} />}
              {pts.length > 1 && (
                <path d={d} fill="none" stroke={color} strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
              )}
              {pts.map((p) => {
                const isActive = hovered?.ticker === t && hovered?.fiscal_year === p.row.fiscal_year;
                return (
                  <circle
                    key={`${t}-${p.row.fiscal_year}`}
                    cx={p.x}
                    cy={p.y}
                    r={isActive ? 6 : 4}
                    fill={isActive ? color : "var(--chart-node-fill)"}
                    stroke={color}
                    strokeWidth="2.2"
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHovered({ ...p.row, _x: p.x })}
                    onMouseLeave={() => setHovered(null)}
                  />
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function ComparisonBarChart({ rows, tickers, years, metric, barColor = null }) {
  const [hovered, setHovered] = useState(null);
  const matching = rows.filter((r) => r.metric === metric && r.status === "ok" && r.value !== null);
  const unit = matching[0]?.unit || "USD";

  if (!matching.length || !tickers.length) {
    return <div className="empty-chart">No verified peer comparison values for {formatMetricLabel(metric)}.</div>;
  }

  const values = matching.map((r) => Number(r.value));
  const minVal = Math.min(0, ...values);
  const maxVal = Math.max(0, ...values) * 1.12 || 1;

  const W = 420;
  const H = 240;
  const padL = 54;
  const padR = 14;
  const padT = 16;
  const padB = 30;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const yFor = (val) => padT + innerH - ((val - minVal) / (maxVal - minVal || 1)) * innerH;
  const zeroY = yFor(0);
  const groupW = innerW / tickers.length;
  const barW = Math.min(36, (groupW * 0.68) / Math.max(1, years.length));
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => minVal + t * (maxVal - minVal));

  return (
    <div className="chart-wrap">
      {years.length > 1 && (
        <div className="chart-legend">
          {years.map((yr, i) => (
            <span key={yr} className="legend-item">
              <span className="legend-dot" style={{ background: barColor || PALETTE[i % PALETTE.length] }} />
              FY{yr}
            </span>
          ))}
        </div>
      )}

      {hovered && (
        <div className="chart-tooltip-box">
          <strong>{hovered.ticker} (FY{hovered.fiscal_year})</strong>
          <span>
            {formatMetricLabel(metric)}: {formatValue(hovered.value, hovered.unit)} ({formatExactValue(hovered.value, hovered.unit)})
          </span>
        </div>
      )}

      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-label={`${formatMetricLabel(metric)} company comparison`}>
        {yTicks.map((tv, idx) => {
          const y = yFor(tv);
          return (
            <g key={idx}>
              <line x1={padL} y1={y} x2={W - padR} y2={y} className="chart-grid" strokeDasharray="3 3" />
              <text x={padL - 8} y={y + 4} textAnchor="end" className="chart-axis-text">
                {niceTickLabel(tv, unit)}
              </text>
            </g>
          );
        })}
        <line x1={padL} y1={zeroY} x2={W - padR} y2={zeroY} className="chart-zero-axis" />

        {tickers.map((t, ti) => {
          const centerX = padL + groupW * (ti + 0.5);
          const totalBarsW = years.length * barW + Math.max(0, years.length - 1) * 4;
          const startX = centerX - totalBarsW / 2;
          return (
            <g key={t}>
              <text x={centerX} y={H - 8} textAnchor="middle" className="chart-axis-text">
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
                const color = barColor || PALETTE[yi % PALETTE.length];
                const isHov = hovered?.ticker === t && hovered?.fiscal_year === yr;
                return (
                  <g key={`${t}-${yr}`}>
                    {isHov && (
                      <rect
                        x={x - 6}
                        y={padT}
                        width={barW + 12}
                        height={innerH}
                        fill="rgba(255, 255, 255, 0.14)"
                        rx="4"
                      />
                    )}
                    <rect
                      x={x}
                      y={y}
                      width={barW}
                      height={h}
                      rx="5"
                      fill={color}
                      opacity={hovered && !isHov ? 0.55 : 0.96}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={() => setHovered(row)}
                      onMouseLeave={() => setHovered(null)}
                    />
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function SharePieChart({ rows, tickers, year, metric }) {
  const [hovered, setHovered] = useState(null);
  const items = tickers
    .map((t, i) => {
      const row = rows.find((r) => r.ticker === t && r.fiscal_year === year && r.metric === metric && r.status === "ok" && Number(r.value) > 0);
      return row ? { ticker: t, value: Number(row.value), row, color: PIE_PALETTE[i % PIE_PALETTE.length] } : null;
    })
    .filter(Boolean);

  const total = items.reduce((acc, it) => acc + it.value, 0);
  if (!items.length || total <= 0) {
    return <div className="empty-chart">No positive share breakdown available for FY{year}.</div>;
  }

  const cx = 180;
  const cy = 115;
  const r = 74;
  let angle = -Math.PI / 2;

  const slices = items.map((it) => {
    const frac = it.value / total;
    const sweep = frac * Math.PI * 2;
    const start = angle;
    const end = angle + sweep;
    angle = end;
    const mid = (start + end) / 2;
    const x1 = cx + r * Math.cos(start);
    const y1 = cy + r * Math.sin(start);
    const x2 = cx + r * Math.cos(end);
    const y2 = cy + r * Math.sin(end);
    const lx = cx + (r + 22) * Math.cos(mid);
    const ly = cy + (r + 22) * Math.sin(mid);
    const large = sweep > Math.PI ? 1 : 0;
    const path = `M ${cx} ${cy} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)} Z`;
    return { ...it, pct: (frac * 100).toFixed(0), path, lx, ly, anchor: Math.cos(mid) >= 0 ? "start" : "end" };
  });

  return (
    <div className="chart-wrap">
      {hovered && (
        <div className="chart-tooltip-box">
          <strong>{hovered.ticker} ({hovered.pct}%)</strong>
          <span>{formatValue(hovered.value, hovered.row.unit)}</span>
        </div>
      )}
      <svg viewBox="0 0 360 230" className="svg-chart" role="img" aria-label={`${formatMetricLabel(metric)} distribution`}>
        {slices.map((s) => (
          <g key={s.ticker}>
            <path
              d={s.path}
              fill={s.color}
              stroke="var(--surface)"
              strokeWidth="2"
              opacity={hovered && hovered.ticker !== s.ticker ? 0.65 : 1}
              style={{ cursor: "pointer" }}
              onMouseEnter={() => setHovered(s)}
              onMouseLeave={() => setHovered(null)}
            />
            <text
              x={s.lx}
              y={s.ly}
              textAnchor={s.anchor}
              style={{ fill: s.color, fontSize: "11px", fontWeight: 600 }}
            >
              {s.ticker} {s.pct}%
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
