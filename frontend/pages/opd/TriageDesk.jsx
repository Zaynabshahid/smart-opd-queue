import { useState } from "react";

import { api } from "../../components/api.js";
import { capitalise, mins, PRIORITIES } from "../../components/format.js";
import { Card, Empty, LiveDot, Notice, PriorityBadge } from "../../components/ui.jsx";
import { useLiveResource } from "../../components/useLive.js";

function LevelButtons({ current, onPick, disabled }) {
  return (
    <div className="levels">
      {PRIORITIES.map((p) => (
        <button
          key={p.level}
          className={"level level-" + p.level + (current === p.level ? " chosen" : "")}
          onClick={() => onPick(p.level)}
          disabled={disabled}
          title={p.en}
        >
          <span className="level-num">{p.level}</span>
          <span className="level-name">{p.en}</span>
        </button>
      ))}
    </div>
  );
}

export default function TriageDesk() {
  const { data: queue, error: loadError, reload, connected } = useLiveResource("/queue");
  const [consult, setConsult] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);

  async function triage(patient, level) {
    setBusyId(patient.id);
    setError(null);
    try {
      const body = { priority: level };
      if (consult[patient.id]) body.est_consult_mins = Number(consult[patient.id]);
      const updated = await api.post("/triage/" + patient.id, body);
      setMessage(`Token ${updated.token} set to level ${level} (${PRIORITIES[level - 1].en}).`);
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  const awaiting = queue ? queue.awaiting_triage : [];
  const waiting = queue
    ? Object.entries(queue.departments).flatMap(([dept, d]) => d.waiting.map((p) => ({ ...p, department: dept })))
    : [];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Triage desk</h1>
          <p className="muted">The nurse decides how urgent each patient is. The system only orders the queue.</p>
        </div>
        <LiveDot connected={connected} />
      </div>
      <Notice kind="error" onClose={() => setError(null)}>{error || loadError}</Notice>
      <Notice kind="success" onClose={() => setMessage(null)}>{message}</Notice>

      <Card title={`Waiting for triage (${awaiting.length})`}>
        {awaiting.length === 0 ? (
          <Empty>No one is waiting for triage.</Empty>
        ) : (
          <div className="triage-list">
            {awaiting.map((p) => (
              <div className="triage-row" key={p.id}>
                <div className="triage-who">
                  <span className="token-chip big">{p.token}</span>
                  <div>
                    <strong>{p.name}</strong>
                    <div className="muted">{capitalise(p.department)} · waiting {mins(p.waited_mins)}</div>
                  </div>
                </div>
                <input
                  className="consult-input"
                  type="number"
                  min="1"
                  max="120"
                  placeholder="consult min"
                  title="Expected consult minutes (optional)"
                  value={consult[p.id] || ""}
                  onChange={(e) => setConsult({ ...consult, [p.id]: e.target.value })}
                />
                <LevelButtons onPick={(level) => triage(p, level)} disabled={busyId === p.id} />
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card title={`Already triaged, still waiting (${waiting.length})`} className="spaced">
        <p className="muted small">The level can still be changed until the doctor calls the patient.</p>
        {waiting.length === 0 ? (
          <Empty>No triaged patients are waiting.</Empty>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Token</th><th>Name</th><th>Department</th><th>Level</th><th className="num">Waited</th><th>Change level</th>
              </tr>
            </thead>
            <tbody>
              {waiting.map((p) => (
                <tr key={p.id}>
                  <td><span className="token-chip">{p.token}</span></td>
                  <td>{p.name}</td>
                  <td>{capitalise(p.department)}</td>
                  <td><PriorityBadge level={p.priority} /></td>
                  <td className="num">{mins(p.waited_mins)}</td>
                  <td>
                    <div className="levels compact">
                      {PRIORITIES.map((lv) => (
                        <button
                          key={lv.level}
                          className={"level level-" + lv.level + (p.priority === lv.level ? " chosen" : "")}
                          disabled={busyId === p.id || p.priority === lv.level}
                          onClick={() => triage(p, lv.level)}
                          title={lv.en}
                        >
                          {lv.level}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
