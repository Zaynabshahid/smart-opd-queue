import { useEffect, useMemo, useRef, useState } from "react";

import { api } from "../../components/api.js";
import { Button, Card, Notice } from "../../components/ui.jsx";

// Stages whose capacity the backend lets us change (GET /bottleneck?lab=...).
// Consult rooms are worked out from the doctors' average consult time.
const ADJUSTABLE = [
  { key: "parchi", stage: "Parchi", label: "Parchi counter" },
  { key: "triage", stage: "Triage", label: "Triage desk" },
  { key: "lab", stage: "Lab", label: "Lab" },
  { key: "pharmacy", stage: "Pharmacy", label: "Pharmacy" },
];

const PRESETS = [
  { name: "Today", values: {} },
  { name: "One triage nurse", values: { triage: 18 } },
  { name: "Parchi printer down", values: { parchi: 12 } },
  { name: "Extra triage staff", values: { triage: 140 } },
];

const COL = 170;
const ROW = 70;
const BOX_W = 118;
const BOX_H = 46;
const BIG = 5000; // capacities at or above this are shown as "no limit"

// Put each stage in a column by its longest distance from the entrance, so
// every corridor points to the right.
function layout(stages, edges) {
  const names = stages.map((s) => s.name);
  const layer = Object.fromEntries(names.map((n) => [n, 0]));
  for (let i = 0; i < names.length; i++) {
    let changed = false;
    for (const [a, b] of edges) {
      if (layer[b] < layer[a] + 1 && layer[a] + 1 < names.length) {
        layer[b] = layer[a] + 1;
        changed = true;
      }
    }
    if (!changed) break;
  }
  const columns = {};
  names.forEach((n) => (columns[layer[n]] = [...(columns[layer[n]] || []), n]));
  const tallest = Math.max(...Object.values(columns).map((c) => c.length));
  const height = tallest * ROW + 30;
  const pos = {};
  Object.entries(columns).forEach(([col, list]) => {
    const top = (height - list.length * ROW) / 2;
    list.forEach((n, i) => {
      pos[n] = { x: 20 + Number(col) * COL, y: top + i * ROW + (ROW - BOX_H) / 2 };
    });
  });
  const width = 20 + (Math.max(...Object.keys(columns).map(Number)) + 1) * COL;
  return { pos, width, height };
}

function Graph({ result }) {
  const { stages, edges } = result;
  const { pos, width, height } = useMemo(() => layout(stages, edges), [stages, edges]);
  const cutStages = new Set(result.bottleneck || []);
  const cutEdgeKeys = new Set((result.cut || []).filter((c) => c.kind === "edge").map((c) => c.from + ">" + c.to));
  const sourceSide = new Set(result.source_side || []);
  const flowOf = Object.fromEntries((result.flows || []).map((f) => [f.from + ">" + f.to, f.flow]));
  const maxFlow = Math.max(1, result.max_flow || 1);

  return (
    <svg className="flow-graph" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Hospital flow graph">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" className="flow-arrow" />
        </marker>
      </defs>
      {edges.map(([a, b]) => {
        const p = pos[a], q = pos[b];
        const x1 = p.x + BOX_W, y1 = p.y + BOX_H / 2, x2 = q.x, y2 = q.y + BOX_H / 2;
        const mid = (x1 + x2) / 2;
        const flow = flowOf[a + ">" + b] ?? null;
        const cut = cutEdgeKeys.has(a + ">" + b);
        const width = flow ? 1.5 + (flow / maxFlow) * 9 : 1.2;
        const d = x2 > x1
          ? `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}`
          : `M${x1},${y1} C${x1 + 60},${y1 - 70} ${x2 - 60},${y2 - 70} ${x2},${y2}`;
        return (
          <g key={a + ">" + b}>
            <path d={d} fill="none" className={"flow-edge" + (flow ? " used" : "") + (cut ? " cut" : "")} strokeWidth={width} markerEnd="url(#arrow)" />
            {flow > 0 && (
              <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 4} className="flow-label">{flow}</text>
            )}
          </g>
        );
      })}
      {stages.map((s) => {
        const p = pos[s.name];
        const through = result.stage_flow ? result.stage_flow[s.name] : null;
        const unlimited = s.capacity === null || s.capacity === undefined || s.capacity >= BIG;
        const cls = "flow-node" + (cutStages.has(s.name) ? " cut" : "") + (sourceSide.has(s.name) ? " source-side" : "");
        return (
          <g key={s.name} transform={`translate(${p.x},${p.y})`} className={cls}>
            <rect width={BOX_W} height={BOX_H} rx="8" />
            <text x={BOX_W / 2} y="19" className="flow-node-name">{s.name}</text>
            <text x={BOX_W / 2} y="36" className="flow-node-cap">
              {unlimited ? "no limit" : `${through ?? "?"} / ${s.capacity} per hr`}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export default function Bottleneck() {
  const [values, setValues] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [defaults, setDefaults] = useState(null);
  const timer = useRef();

  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const query = new URLSearchParams(Object.entries(values).map(([k, v]) => [k, String(v)])).toString();
      try {
        const data = await api.get("/bottleneck" + (query ? "?" + query : ""));
        setResult(data);
        setError(null);
        if (!defaults) {
          const caps = Object.fromEntries(data.stages.map((s) => [s.name, s.capacity]));
          setDefaults(Object.fromEntries(ADJUSTABLE.map((a) => [a.key, caps[a.stage]])));
        }
      } catch (err) {
        setError(err.message);
      }
    }, 150);
    return () => clearTimeout(timer.current);
  }, [values]); // eslint-disable-line react-hooks/exhaustive-deps

  const current = (key) => values[key] ?? (defaults ? defaults[key] : 1);
  const bottleneckNames = result ? result.bottleneck || [] : [];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Where does the OPD get stuck?</h1>
          <p className="muted">
            Patients per hour through each stage. Edmonds Karp finds the maximum flow from Entry to Exit, and the minimum cut
            shows which stages hold it back. Speeding up any other stage does not help.
          </p>
        </div>
      </div>
      <Notice kind="error">{error}</Notice>

      {result && (
        <div className="grid grid-3 bn-summary">
          <Card>
            <div className="stat"><strong>{result.max_flow}</strong><span>patients per hour, at most</span></div>
          </Card>
          <Card className="bn-bottleneck">
            <div className="stat">
              <strong>{bottleneckNames.length ? bottleneckNames.join(", ") : (result.cut_edges || []).map((e) => e.join("→")).join(", ")}</strong>
              <span>bottleneck (minimum cut)</span>
            </div>
          </Card>
          <Card>
            <div className="stat"><strong>{result.augmenting_paths ?? "-"}</strong><span>augmenting paths found by BFS</span></div>
          </Card>
        </div>
      )}

      <div className="bn-layout">
        <Card title="Change a stage">
          <div className="stack">
            {ADJUSTABLE.map((a) => (
              <Field2 key={a.key} label={a.label} value={current(a.key)} isCut={bottleneckNames.includes(a.stage)}>
                <input
                  type="range"
                  min="1"
                  max="160"
                  value={current(a.key)}
                  onChange={(e) => setValues({ ...values, [a.key]: Number(e.target.value) })}
                />
              </Field2>
            ))}
            <div className="presets">
              {PRESETS.map((p) => (
                <Button key={p.name} variant="secondary" size="sm" onClick={() => setValues(p.values)}>
                  {p.name}
                </Button>
              ))}
            </div>
            <p className="muted small">
              Consult rooms handle 60 ÷ average consult minutes patients per hour each, taken from the real doctors. Patients may
              skip the lab and pharmacy, so those two only become the bottleneck when every patient has to pass them.
            </p>
          </div>
        </Card>

        <Card title="Hospital graph" actions={<span className="legend"><i className="lg-cut" /> min cut <i className="lg-src" /> reachable side</span>}>
          {result ? <Graph result={result} /> : <p className="muted">Loading…</p>}
        </Card>
      </div>

      {result && result.cut && (
        <Card title="The minimum cut" className="spaced">
          <table>
            <thead><tr><th>Cut item</th><th>Kind</th><th className="num">Capacity per hour</th></tr></thead>
            <tbody>
              {result.cut.map((c) => (
                <tr key={c.name || c.from + c.to}>
                  <td>{c.name || `${c.from} → ${c.to}`}</td>
                  <td>{c.kind === "stage" ? "stage" : "corridor"}</td>
                  <td className="num">{c.capacity}</td>
                </tr>
              ))}
              <tr className="total-row">
                <td colSpan="2">Total = maximum flow</td>
                <td className="num">{result.cut.reduce((s, c) => s + c.capacity, 0)}</td>
              </tr>
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}

function Field2({ label, value, isCut, children }) {
  return (
    <label className={"slider" + (isCut ? " is-cut" : "")}>
      <span className="slider-head">
        <span>{label}</span>
        <strong>{value} / hr</strong>
      </span>
      {children}
    </label>
  );
}
