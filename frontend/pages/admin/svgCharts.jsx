// Small chart pieces for the admin pages, drawn in plain SVG like the
// bottleneck graph in pages/opd. No chart library is needed.

// The five strategies, in the backend's order, with the chart series colours
// from components/theme.css (--chart-1 to --chart-5).
export const STRATEGIES = [
  { key: "fcfs", label: "FCFS", long: "First come first served", color: "#3E5A55" },
  { key: "sjf", label: "SJF", long: "Shortest job first", color: "#C99A4B" },
  { key: "priority", label: "Priority", long: "Priority", color: "#5D8898" },
  { key: "priority_aging", label: "Aging", long: "Priority with aging", color: "#B5523B" },
  { key: "smith", label: "Smith", long: "Smith's rule", color: "#A5A78B" },
];
export const STRATEGY = Object.fromEntries(STRATEGIES.map((s) => [s.key, s]));

// Metrics returned by POST /simulate. better says which way is good.
export const METRICS = [
  { key: "avg_wait", label: "Average wait", unit: "min", better: "low" },
  { key: "max_wait", label: "Longest wait", unit: "min", better: "low" },
  { key: "critical_wait", label: "Critical patients' wait", unit: "min", better: "low" },
  { key: "left_unseen", label: "Left unseen", unit: "", better: "low" },
  { key: "doctor_utilization", label: "Doctor utilization", unit: "%", better: "high" },
  { key: "patients_served", label: "Patients served", unit: "", better: "high" },
];

export function formatMetric(metric, value) {
  if (value === null || value === undefined) return "-";
  if (metric.unit === "%") return Math.round(value * 100) + "%";
  if (metric.unit === "min") return (Math.round(value * 10) / 10).toFixed(1) + " min";
  return String(value);
}

// Round numbers for an axis: 0, step, 2 step ... up to at least max.
export function niceTicks(max, count = 4) {
  if (!(max > 0)) return [0, 1];
  const raw = max / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const f = raw / power;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * power;
  const ticks = [];
  for (let i = 0; ; i++) {
    const v = Number((i * step).toFixed(6));
    ticks.push(v);
    if (v >= max) break;
  }
  return ticks;
}

function tickLabel(v) {
  return Math.abs(v) >= 1000 ? v / 1000 + "k" : String(Number(v.toFixed(2)));
}

// Vertical bars, one per item: [{ key, label, value, color, text }].
export function BarChart({ items, height = 190, ariaLabel }) {
  const W = 320, H = height, L = 40, R = 8, T = 18, B = 26;
  const max = Math.max(0, ...items.map((i) => i.value));
  const ticks = niceTicks(max);
  const top = ticks[ticks.length - 1] || 1;
  const y = (v) => T + (H - T - B) * (1 - v / top);
  const slot = (W - L - R) / Math.max(1, items.length);
  const barW = Math.min(44, slot * 0.62);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={ariaLabel}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="chart-grid" />
          <text x={L - 6} y={y(t) + 3} className="chart-tick" textAnchor="end">{tickLabel(t)}</text>
        </g>
      ))}
      {items.map((item, i) => {
        const x = L + slot * i + (slot - barW) / 2;
        return (
          <g key={item.key}>
            <rect x={x} y={y(item.value)} width={barW} height={Math.max(0, y(0) - y(item.value))} rx="3" fill={item.color} />
            <text x={x + barW / 2} y={y(item.value) - 4} className="chart-value" textAnchor="middle">{item.text ?? item.value}</text>
            <text x={x + barW / 2} y={H - 8} className="chart-tick" textAnchor="middle">{item.label}</text>
          </g>
        );
      })}
    </svg>
  );
}

// Lines with points: series = [{ key, label, color, points: [[x, y], ...] }].
export function LineChart({ series, xLabel, yLabel, height = 280, ariaLabel }) {
  const W = 620, H = height, L = 52, R = 14, T = 12, B = 42;
  const all = series.flatMap((s) => s.points);
  if (all.length === 0) return null;
  const xs = all.map((p) => p[0]);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const ticks = niceTicks(Math.max(...all.map((p) => p[1])));
  const top = ticks[ticks.length - 1] || 1;
  const x = (v) => L + (W - L - R) * (maxX === minX ? 0.5 : (v - minX) / (maxX - minX));
  const y = (v) => T + (H - T - B) * (1 - v / top);
  const xTicks = [...new Set(xs)].sort((a, b) => a - b);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={ariaLabel}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="chart-grid" />
          <text x={L - 6} y={y(t) + 3} className="chart-tick" textAnchor="end">{tickLabel(t)}</text>
        </g>
      ))}
      {xTicks.map((t) => (
        <text key={t} x={x(t)} y={H - B + 16} className="chart-tick" textAnchor="middle">{tickLabel(t)}</text>
      ))}
      <text x={(L + W - R) / 2} y={H - 6} className="chart-axis" textAnchor="middle">{xLabel}</text>
      <text x={12} y={(T + H - B) / 2} className="chart-axis" textAnchor="middle" transform={`rotate(-90 12 ${(T + H - B) / 2})`}>{yLabel}</text>
      {series.map((s) => (
        <g key={s.key}>
          <polyline fill="none" stroke={s.color} strokeWidth="2.2" points={s.points.map((p) => `${x(p[0])},${y(p[1])}`).join(" ")} />
          {s.points.map((p) => (
            <circle key={p[0]} cx={x(p[0])} cy={y(p[1])} r="3.6" fill={s.color} stroke="white" strokeWidth="1.2">
              <title>{`${s.label}: ${p[1]} at ${p[0]}`}</title>
            </circle>
          ))}
        </g>
      ))}
    </svg>
  );
}

// Approximation ratios sorted from worst to best, with the theoretical bound.
export function RatioChart({ ratios, bound, boundLabel, color, height = 250, ariaLabel }) {
  const W = 560, H = height, L = 44, R = 12, T = 12, B = 34;
  const sorted = [...ratios].sort((a, b) => b - a);
  const lo = 0.95;
  const hi = Math.max(bound, ...sorted) + 0.08;
  const x = (i) => L + (W - L - R) * (sorted.length <= 1 ? 0.5 : i / (sorted.length - 1));
  const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const step = hi > 1.6 ? 0.2 : 0.1;
  const yTicks = [];
  for (let i = 0; 1 + i * step <= hi; i++) yTicks.push(Number((1 + i * step).toFixed(2)));
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={ariaLabel}>
      {yTicks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className={t === 1 ? "chart-base" : "chart-grid"} />
          <text x={L - 6} y={y(t) + 3} className="chart-tick" textAnchor="end">{t.toFixed(1)}</text>
        </g>
      ))}
      <line x1={L} x2={W - R} y1={y(bound)} y2={y(bound)} className="chart-bound" />
      <text x={W - R} y={y(bound) - 5} className="chart-bound-label" textAnchor="end">{boundLabel}</text>
      {sorted.map((r, i) => (
        <circle key={i} cx={x(i)} cy={y(r)} r="2.2" fill={color} />
      ))}
      <text x={(L + W - R) / 2} y={H - 8} className="chart-axis" textAnchor="middle">Cases, sorted from worst ratio to best</text>
    </svg>
  );
}

export function Legend({ items }) {
  return (
    <span className="legend admin-legend">
      {items.map((s) => (
        <span key={s.key}>
          <i style={{ background: s.color }} /> {s.label}
        </span>
      ))}
    </span>
  );
}
