import { useCallback, useEffect, useState } from "react";

import { api } from "../../components/api.js";
import { Button, Card, Field, Notice } from "../../components/ui.jsx";
import approximation from "./approximation.json";
import { Legend, LineChart, RatioChart, STRATEGIES } from "./svgCharts.jsx";

// Patient counts for the "wait against number of patients" chart. Each one is
// one POST /simulate call that runs all five strategies on the same day.
const SIZES = [25, 50, 75, 100, 150, 200, 250, 300, 400];

const METHODS = [
  { key: "greedy", title: "Greedy list scheduling", bound: 2, boundLabel: "2x bound", color: "#257de0",
    note: "Each patient goes to the doctor free soonest, in arrival order." },
  { key: "lpt", title: "LPT (longest first, then greedy)", bound: 4 / 3, boundLabel: "4/3 bound", color: "#f47230",
    note: "The longest consults are placed first, then the same greedy rule." },
];

function Sweep() {
  const [settings, setSettings] = useState({ num_doctors: 3, seed: 42 });
  const [points, setPoints] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (s) => {
    setBusy(true);
    setError(null);
    try {
      const answers = await Promise.all(
        SIZES.map((n) =>
          api.post("/simulate", { strategy: "all", num_doctors: Number(s.num_doctors), num_patients: n, seed: Number(s.seed) })
        )
      );
      setPoints(answers);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    run({ num_doctors: 3, seed: 42 });
  }, [run]);

  const series = (metric) =>
    STRATEGIES.map((s) => ({
      ...s,
      points: (points || []).map((answer) => [answer.num_patients, answer.results[s.key][metric]]),
    }));

  return (
    <>
      <Card
        title="Waiting time as the OPD gets busier"
        actions={
          <form className="row" onSubmit={(e) => { e.preventDefault(); run(settings); }}>
            <Field label="Doctors">
              <input type="number" min="1" max="50" value={settings.num_doctors} onChange={(e) => setSettings({ ...settings, num_doctors: e.target.value })} required />
            </Field>
            <Field label="Seed">
              <input type="number" step="1" value={settings.seed} onChange={(e) => setSettings({ ...settings, seed: e.target.value })} required />
            </Field>
            <Button variant="secondary" type="submit" disabled={busy}>{busy ? "Running…" : "Run again"}</Button>
          </form>
        }
      >
        <Notice kind="error">{error}</Notice>
        {points ? (
          <div className="grid grid-2">
            <div>
              <h3 className="admin-chart-title">Average wait</h3>
              <LineChart series={series("avg_wait")} xLabel="Patients in the day" yLabel="Minutes" ariaLabel="Average wait against number of patients" />
            </div>
            <div>
              <h3 className="admin-chart-title">Critical patients' wait</h3>
              <LineChart series={series("critical_wait")} xLabel="Patients in the day" yLabel="Minutes" ariaLabel="Critical wait against number of patients" />
            </div>
          </div>
        ) : (
          <p className="muted">{busy ? "Running the simulator…" : "No results yet."}</p>
        )}
        <Legend items={STRATEGIES} />
        <p className="muted small">
          Every point is a real run of the simulator through POST /simulate. All five strategies at one size see the same patients.
        </p>
      </Card>
    </>
  );
}

function Approximation() {
  const { summary, cases } = approximation;
  return (
    <Card title="Doctor assignment: how close are greedy and LPT to the best possible?" className="spaced">
      <p className="muted">
        {summary.cases} small random cases ({summary.doctors[0]} to {summary.doctors[1]} doctors, {summary.patients[0]} to{" "}
        {summary.patients[1]} patients). Brute force tries every assignment to find the shortest possible day (the optimal
        makespan). Each dot is one case: the method's makespan divided by the optimum.
      </p>
      <div className="grid grid-2">
        {METHODS.map((m) => {
          const s = summary[m.key];
          return (
            <div key={m.key} className="stack">
              <h3 className="admin-chart-title">{m.title}</h3>
              <div className="admin-three">
                <div className="stat"><strong>{s.worst_ratio.toFixed(3)}</strong><span>worst ratio</span></div>
                <div className="stat"><strong>{s.average_ratio.toFixed(3)}</strong><span>average ratio</span></div>
                <div className="stat"><strong>{s.optimal_cases}</strong><span>of {summary.cases} cases optimal</span></div>
              </div>
              <RatioChart ratios={cases.map((c) => c[m.key + "_ratio"])} bound={m.bound} boundLabel={m.boundLabel} color={m.color} ariaLabel={m.title + " ratios"} />
              <p className={"small " + (s.within_bound ? "admin-ok" : "admin-bad")}>
                {s.within_bound ? "Every case is within" : "Some cases break"} the bound {s.bound}. {m.note}
              </p>
            </div>
          );
        })}
      </div>
      <p className="muted small">
        Recorded by <code>python -m simulator.experiment</code> with seed {summary.seed}. Run it again to update these numbers.
      </p>
    </Card>
  );
}

export default function Charts() {
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Strategy and assignment charts</h1>
          <p className="muted">
            How the five scheduling strategies compare as the day gets busier, and how good the fast doctor assignment rules are
            compared with the exact answer.
          </p>
        </div>
      </div>
      <Sweep />
      <Approximation />
    </>
  );
}
