import { useState } from "react";

import { api } from "../../components/api.js";
import { Button, Card, Empty, Field, Notice } from "../../components/ui.jsx";
import { BarChart, formatMetric, Legend, METRICS, STRATEGIES, STRATEGY } from "./svgCharts.jsx";

// Same limits as the backend (backend/schemas.py SimulateRequest).
const LIMITS = { num_doctors: [1, 50], num_patients: [1, 5000] };

// The best value in each column, so it can be highlighted.
function bestValues(rows) {
  const best = {};
  METRICS.forEach((m) => {
    const values = rows.map((r) => r[m.key]);
    best[m.key] = m.better === "low" ? Math.min(...values) : Math.max(...values);
  });
  return best;
}

export default function Simulation() {
  const [form, setForm] = useState({ strategy: "all", num_doctors: 3, num_patients: 200, seed: 42 });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function run(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = {
        strategy: form.strategy,
        num_doctors: Number(form.num_doctors),
        num_patients: Number(form.num_patients),
        seed: Number(form.seed),
      };
      setResult(await api.post("/simulate", body));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const rows = result ? STRATEGIES.filter((s) => result.results[s.key]).map((s) => result.results[s.key]) : [];
  const best = rows.length > 1 ? bestValues(rows) : {};

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Simulate an OPD day</h1>
          <p className="muted">
            The simulator makes one OPD day from the seed, with a heavy morning rush, and runs it through the real queue engine.
            Every strategy sees exactly the same patients, so the numbers can be compared fairly.
          </p>
        </div>
      </div>
      <Notice kind="error" onClose={() => setError(null)}>{error}</Notice>

      <div className="admin-layout">
        <Card title="Settings">
          <form className="stack" onSubmit={run}>
            <Field label="Strategy">
              <select value={form.strategy} onChange={set("strategy")}>
                <option value="all">All five, same day</option>
                {STRATEGIES.map((s) => (
                  <option key={s.key} value={s.key}>{s.long}</option>
                ))}
              </select>
            </Field>
            <Field label="Doctors" hint="1 to 50">
              <input type="number" min={LIMITS.num_doctors[0]} max={LIMITS.num_doctors[1]} value={form.num_doctors} onChange={set("num_doctors")} required />
            </Field>
            <Field label="Patients" hint="1 to 5000 in one day">
              <input type="number" min={LIMITS.num_patients[0]} max={LIMITS.num_patients[1]} value={form.num_patients} onChange={set("num_patients")} required />
            </Field>
            <Field label="Seed" hint="The same seed always gives the same day.">
              <input type="number" step="1" value={form.seed} onChange={set("seed")} required />
            </Field>
            <Button type="submit" disabled={busy}>{busy ? "Running…" : "Run simulation"}</Button>
            <p className="muted small">The OPD opens at 8:00, the last token is at 12:00, and no consult starts after 14:00.</p>
          </form>
        </Card>

        <div className="stack">
          {!result ? (
            <Card><Empty>Choose the settings and press Run simulation.</Empty></Card>
          ) : (
            <>
              <Card title={`Results: ${result.num_doctors} doctors, ${result.num_patients} patients, seed ${result.seed}`}>
                <table>
                  <thead>
                    <tr>
                      <th>Strategy</th>
                      {METRICS.map((m) => <th key={m.key} className="num">{m.label}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.strategy}>
                        <td><span className="admin-swatch" style={{ background: STRATEGY[r.strategy].color }} /> {STRATEGY[r.strategy].long}</td>
                        {METRICS.map((m) => (
                          <td key={m.key} className={"num" + (best[m.key] === r[m.key] ? " admin-best" : "")}>{formatMetric(m, r[m.key])}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                {rows.length > 1 && <p className="muted small">The best value in each column is in bold.</p>}
              </Card>

              <div className="grid grid-3">
                {METRICS.map((m) => (
                  <Card key={m.key} title={m.label + (m.unit === "min" ? " (min)" : "")}>
                    <BarChart
                      ariaLabel={m.label}
                      items={rows.map((r) => ({
                        key: r.strategy,
                        label: STRATEGY[r.strategy].label,
                        value: m.unit === "%" ? r[m.key] * 100 : r[m.key],
                        text: m.unit === "%" ? Math.round(r[m.key] * 100) + "%" : Math.round(r[m.key] * 10) / 10,
                        color: STRATEGY[r.strategy].color,
                      }))}
                    />
                  </Card>
                ))}
              </div>
              <Legend items={rows.map((r) => STRATEGY[r.strategy])} />
            </>
          )}
        </div>
      </div>
    </>
  );
}
