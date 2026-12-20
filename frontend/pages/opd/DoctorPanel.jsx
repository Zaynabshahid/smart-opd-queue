import { useEffect, useState } from "react";

import { api } from "../../components/api.js";
import { capitalise, mins } from "../../components/format.js";
import { Button, Card, Empty, Field, LiveDot, Notice, PriorityBadge } from "../../components/ui.jsx";
import { useLiveResource } from "../../components/useLive.js";

const STORE_KEY = "opd.doctorId";

export default function DoctorPanel() {
  const { data: queue, error: loadError, reload, connected } = useLiveResource("/queue");
  const [doctorId, setDoctorId] = useState(() => Number(localStorage.getItem(STORE_KEY)) || null);
  const [current, setCurrent] = useState(null); // full patient record of the last call
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);

  const doctors = queue ? queue.doctors : [];
  const doctor = doctors.find((d) => d.id === doctorId) || null;

  useEffect(() => {
    if (!doctorId && doctors.length) setDoctorId(doctors[0].id);
  }, [doctorId, doctors]);

  useEffect(() => {
    if (doctorId) localStorage.setItem(STORE_KEY, String(doctorId));
    setCurrent(null);
  }, [doctorId]);

  async function callNext() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.post(`/doctors/${doctorId}/next`);
      setCurrent(result.patient);
      if (!result.patient) {
        setNotice(
          result.finished_token
            ? `Token ${result.finished_token} marked as seen. No one else is waiting.`
            : "No one is waiting for this department."
        );
      }
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const line = doctor && queue ? queue.departments[doctor.department] : null;
  const shown = current && doctor && current.token === doctor.current_token ? current : null;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Doctor panel</h1>
          <p className="muted">Press Call next when you are ready. The queue engine picks who goes in.</p>
        </div>
        <div className="row">
          <Field label="Doctor">
            <select value={doctorId || ""} onChange={(e) => setDoctorId(Number(e.target.value))}>
              {doctors.map((d) => (
                <option key={d.id} value={d.id}>
                  Room {d.room} · {d.name} ({capitalise(d.department)})
                </option>
              ))}
            </select>
          </Field>
          <LiveDot connected={connected} />
        </div>
      </div>
      <Notice kind="error" onClose={() => setError(null)}>{error || loadError}</Notice>
      <Notice kind="info" onClose={() => setNotice(null)}>{notice}</Notice>

      {doctor && (
        <div className="grid grid-2">
          <Card className="doctor-card">
            <div className="room-tag">Room {doctor.room}</div>
            <div className="muted">{doctor.name} · {capitalise(doctor.department)}</div>
            <div className="current">
              <div className="current-label">Now seeing</div>
              {doctor.current_token ? (
                <>
                  <div className="current-token">{doctor.current_token}</div>
                  {shown && (
                    <div className="current-meta">
                      {shown.name} <PriorityBadge level={shown.priority} /> · waited {mins(shown.waited_mins)}
                    </div>
                  )}
                </>
              ) : (
                <div className="current-none">No patient</div>
              )}
            </div>
            <Button size="huge" onClick={callNext} disabled={busy}>
              {busy ? "Calling…" : "Call next ▶"}
            </Button>
            <p className="muted small center">
              {line ? `${line.count} waiting in ${doctor.department}` : ""}
              {queue ? ` · strategy: ${queue.strategy.replace("_", " ")}` : ""}
            </p>
          </Card>

          <Card title={`Queue for ${capitalise(doctor.department)}`}>
            {!line || line.count === 0 ? (
              <Empty>No one is waiting.</Empty>
            ) : (
              <table>
                <thead>
                  <tr><th>#</th><th>Token</th><th>Name</th><th>Level</th><th className="num">Waited</th><th className="num">Est. wait</th></tr>
                </thead>
                <tbody>
                  {line.waiting.slice(0, 12).map((p) => (
                    <tr key={p.id} className={p.position === 1 ? "next-row" : ""}>
                      <td>{p.position}</td>
                      <td><span className="token-chip">{p.token}</span></td>
                      <td>{p.name}</td>
                      <td><PriorityBadge level={p.priority} /></td>
                      <td className="num">{mins(p.waited_mins)}</td>
                      <td className="num">{mins(p.est_wait_mins)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {line && line.count > 12 && <p className="muted small">and {line.count - 12} more</p>}
          </Card>
        </div>
      )}
    </>
  );
}
