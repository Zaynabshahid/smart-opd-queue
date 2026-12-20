import { useState } from "react";

import { api } from "../../components/api.js";
import { capitalise, mins } from "../../components/format.js";
import { Button, Card, Empty, Field, LiveDot, Notice, PriorityBadge } from "../../components/ui.jsx";
import { useLiveResource } from "../../components/useLive.js";
import { useDoctors } from "./useDepartments.js";

const STATUS = {
  awaiting_triage: "Waiting for the triage nurse",
  waiting: "Triaged, waiting for the doctor",
  in_consult: "With the doctor",
  done: "Seen",
};

export default function TokenDesk() {
  const { departments, error: doctorError } = useDoctors();
  const { data: queue, connected } = useLiveResource("/queue");
  const [name, setName] = useState("");
  const [department, setDepartment] = useState("");
  const [consult, setConsult] = useState("");
  const [issued, setIssued] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [lookup, setLookup] = useState("");
  const [found, setFound] = useState(null);

  const dept = department || departments[0] || "";

  async function issue(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body = { name, department: dept };
      if (consult) body.est_consult_mins = Number(consult);
      const patient = await api.post("/tokens", body);
      setIssued((list) => [patient, ...list].slice(0, 8));
      setName("");
      setConsult("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function find(e) {
    e.preventDefault();
    setFound(null);
    try {
      setFound(await api.get("/tokens/" + Number(lookup)));
    } catch (err) {
      setFound({ error: err.message });
    }
  }

  const latest = issued[0];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Token desk</h1>
          <p className="muted">Enter the patient's name and department. Only the name, token and department are stored.</p>
        </div>
        <LiveDot connected={connected} />
      </div>
      <Notice kind="error" onClose={() => setError(null)}>{error || doctorError}</Notice>

      <div className="grid grid-2">
        <Card title="New patient">
          <form className="stack" onSubmit={issue}>
            <Field label="Patient name">
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Muhammad Bilal" required maxLength={80} autoFocus />
            </Field>
            <Field label="Department">
              <div className="dept-picker">
                {departments.map((d) => (
                  <button type="button" key={d} className={"dept-option" + (d === dept ? " selected" : "")} onClick={() => setDepartment(d)}>
                    {capitalise(d)}
                  </button>
                ))}
              </div>
            </Field>
            <Field label="Expected consult minutes (optional)" hint="Leave empty to use the department average.">
              <input type="number" min="1" max="120" value={consult} onChange={(e) => setConsult(e.target.value)} />
            </Field>
            <Button type="submit" disabled={busy || !name.trim() || !dept}>
              {busy ? "Issuing…" : "Issue token"}
            </Button>
          </form>
        </Card>

        <div className="stack">
          {latest ? (
            <Card className="issued">
              <div className="issued-label">Token</div>
              <div className="issued-number">{latest.token}</div>
              <div className="issued-meta">
                {latest.name} · {capitalise(latest.department)}
              </div>
              <div className="muted">Please go to the triage desk.</div>
            </Card>
          ) : (
            <Card>
              <Empty>The new token appears here.</Empty>
            </Card>
          )}
          <Card title="Right now">
            <div className="grid grid-3">
              <div className="stat"><strong>{queue ? queue.totals.awaiting_triage : "-"}</strong><span>waiting for triage</span></div>
              <div className="stat"><strong>{queue ? queue.totals.waiting : "-"}</strong><span>waiting for a doctor</span></div>
              <div className="stat"><strong>{queue ? queue.totals.done + queue.totals.in_consult : "-"}</strong><span>called today</span></div>
            </div>
          </Card>
        </div>
      </div>

      <div className="grid grid-2" style={{ marginTop: "1rem" }}>
        <Card title="Issued at this desk">
          {issued.length === 0 ? (
            <Empty>No tokens issued yet.</Empty>
          ) : (
            <table>
              <thead><tr><th>Token</th><th>Name</th><th>Department</th></tr></thead>
              <tbody>
                {issued.map((p) => (
                  <tr key={p.id}>
                    <td><span className="token-chip">{p.token}</span></td>
                    <td>{p.name}</td>
                    <td>{capitalise(p.department)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Card title="Where is my token?">
          <form className="row" onSubmit={find}>
            <Field label="Token number">
              <input type="number" min="1" value={lookup} onChange={(e) => setLookup(e.target.value)} required />
            </Field>
            <Button variant="secondary" type="submit">Look up</Button>
          </form>
          {found && found.error && <p className="muted">{found.error}</p>}
          {found && !found.error && (
            <div className="lookup">
              <div><span className="token-chip">{found.token}</span> {found.name} · {capitalise(found.department)}</div>
              <div>{STATUS[found.status] || found.status} {found.priority && <PriorityBadge level={found.priority} />}</div>
              {found.position && <div>Position <strong>{found.position}</strong> in line, about <strong>{mins(found.est_wait_mins)}</strong></div>}
              {found.room && <div>Room <strong>{found.room}</strong></div>}
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
