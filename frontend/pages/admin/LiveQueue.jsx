import { capitalise, mins, PRIORITIES } from "../../components/format.js";
import { Card, Empty, LiveDot, Notice } from "../../components/ui.jsx";
import { useLiveResource } from "../../components/useLive.js";

const PRIORITY_COLORS = ["var(--p1)", "var(--p2)", "var(--p3)", "var(--p4)", "var(--p5)"];

// One horizontal bar per department, split by triage level.
function DepartmentBars({ departments }) {
  const rows = Object.entries(departments).map(([name, d]) => {
    const byLevel = [0, 0, 0, 0, 0];
    d.waiting.forEach((p) => byLevel[p.priority - 1]++);
    return { name, count: d.count, byLevel };
  });
  const max = Math.max(1, ...rows.map((r) => r.count));
  const W = 560, ROW = 34, L = 110, R = 40;
  const H = rows.length * ROW + 8;
  const scale = (n) => ((W - L - R) * n) / max;
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Queue length by department">
      {rows.map((r, i) => {
        let x = L;
        const y = 6 + i * ROW;
        return (
          <g key={r.name}>
            <text x={L - 8} y={y + 16} className="chart-label" textAnchor="end">{capitalise(r.name)}</text>
            <rect x={L} y={y} width={W - L - R} height={22} rx="4" className="chart-track" />
            {r.byLevel.map((n, level) => {
              if (!n) return null;
              const w = scale(n);
              const seg = (
                <rect key={level} x={x} y={y} width={w} height={22} fill={PRIORITY_COLORS[level]}>
                  <title>{`${n} at level ${level + 1} (${PRIORITIES[level].en})`}</title>
                </rect>
              );
              x += w;
              return seg;
            })}
            <text x={L + scale(r.count) + 6} y={y + 16} className="chart-value">{r.count}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default function LiveQueue() {
  const { data: queue, error, connected } = useLiveResource("/queue");

  const doctors = queue ? queue.doctors : [];
  const perDepartment = {};
  doctors.forEach((d) => (perDepartment[d.department] = (perDepartment[d.department] || 0) + 1));
  const waitingIn = (dept) => (queue && queue.departments[dept] ? queue.departments[dept].count : 0);
  const anyoneWaiting = queue && queue.totals.waiting > 0;
  const shareOf = (d) => waitingIn(d.department) / (perDepartment[d.department] || 1);
  const biggestShare = Math.max(1, ...doctors.map(shareOf));

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Live queue</h1>
          <p className="muted">
            How long each department's line is and how busy each doctor is, right now. Updates by itself whenever a token is
            issued, a patient is triaged or a doctor calls the next patient.
          </p>
        </div>
        <LiveDot connected={connected} />
      </div>
      <Notice kind="error">{error}</Notice>

      <div className="grid grid-3 admin-stats">
        <Card><div className="stat"><strong>{queue ? queue.totals.waiting : "-"}</strong><span>waiting for a doctor</span></div></Card>
        <Card><div className="stat"><strong>{queue ? queue.totals.awaiting_triage : "-"}</strong><span>waiting for triage</span></div></Card>
        <Card><div className="stat"><strong>{queue ? queue.totals.in_consult : "-"}</strong><span>with a doctor now</span></div></Card>
        <Card><div className="stat"><strong>{queue ? queue.totals.done : "-"}</strong><span>seen today</span></div></Card>
        <Card><div className="stat"><strong>{doctors.filter((d) => d.status === "busy").length} / {doctors.length || "-"}</strong><span>doctors busy</span></div></Card>
        <Card><div className="stat"><strong className="admin-strategy">{queue ? queue.strategy : "-"}</strong><span>scheduling strategy in use</span></div></Card>
      </div>

      <div className="grid grid-2">
        <Card
          title="Queue length by department"
          actions={
            <span className="legend admin-legend">
              {PRIORITIES.map((p, i) => (
                <span key={p.level}><i style={{ background: PRIORITY_COLORS[i] }} /> {p.level}</span>
              ))}
            </span>
          }
        >
          {!queue ? (
            <p className="muted">Loading…</p>
          ) : anyoneWaiting ? (
            <DepartmentBars departments={queue.departments} />
          ) : (
            <Empty>Nobody is waiting for a doctor.</Empty>
          )}
          {queue && queue.totals.awaiting_triage > 0 && (
            <p className="muted small">{queue.totals.awaiting_triage} more not yet triaged, so not in a department queue yet.</p>
          )}
        </Card>

        <Card title="Doctor load">
          {doctors.length === 0 ? (
            <Empty>{queue ? "No doctors found." : "Loading…"}</Empty>
          ) : (
            <table>
              <thead>
                <tr><th>Room</th><th>Doctor</th><th>Status</th><th className="num">Free in</th><th className="num">Waiting per doctor</th></tr>
              </thead>
              <tbody>
                {doctors.map((d) => {
                  const share = shareOf(d);
                  return (
                    <tr key={d.id}>
                      <td><strong>{d.room}</strong></td>
                      <td>
                        {d.name}
                        <div className="muted small">{capitalise(d.department)}</div>
                      </td>
                      <td>
                        {d.status === "busy" ? (
                          <span className="admin-busy">Token <span className="token-chip">{d.current_token}</span></span>
                        ) : (
                          <span className="muted">Idle</span>
                        )}
                      </td>
                      <td className="num">{d.status === "busy" ? mins(d.free_at - queue.now) : "-"}</td>
                      <td className="num">
                        <span className="admin-load">
                          <span className="admin-load-bar" style={{ width: (share / biggestShare) * 100 + "%" }} />
                        </span>
                        {Number.isInteger(share) ? share : share.toFixed(1)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <p className="muted small">Doctors in the same department share one queue, so its length is split between them.</p>
        </Card>
      </div>
    </>
  );
}
