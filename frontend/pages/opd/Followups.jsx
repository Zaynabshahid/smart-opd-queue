import { useEffect, useState } from "react";

import { api } from "../../components/api.js";
import { clock, toMinutes } from "../../components/format.js";
import { Button, Card, Empty, Notice } from "../../components/ui.jsx";

// Same morning as planning/examples.py: greedy and DP choose differently.
const EXAMPLE_SLOTS = [
  { start: "09:00", end: "11:00" },
  { start: "14:00", end: "15:00" },
];
const EXAMPLE_REQUESTS = [
  { id: "A", name: "Rukhsana", fixed: true, start: "09:00", duration: 60, weight: 5 },
  { id: "B", name: "Tariq", fixed: true, start: "09:00", duration: 20, weight: 1 },
  { id: "C", name: "Fatima", fixed: true, start: "09:20", duration: 20, weight: 1 },
  { id: "D", name: "Usman", fixed: true, start: "09:40", duration: 20, weight: 1 },
  { id: "E", name: "Zara", fixed: true, start: "10:00", duration: 30, weight: 2 },
  { id: "F", name: "Kamran", fixed: true, start: "10:15", duration: 45, weight: 4 },
  { id: "G", name: "Saima", fixed: true, start: "10:30", duration: 30, weight: 1 },
  { id: "H", name: "Naveed", fixed: false, start: "", duration: 15, weight: 2 },
  { id: "I", name: "Amna", fixed: true, start: "14:00", duration: 20, weight: 3 },
  { id: "J", name: "Asad", fixed: true, start: "14:05", duration: 55, weight: 2 },
  { id: "K", name: "Mehwish", fixed: true, start: "11:40", duration: 20, weight: 3 },
];

const METHOD_INFO = {
  greedy: { title: "Greedy · activity selection", goal: "books the most follow ups" },
  dp: { title: "DP · weighted interval scheduling", goal: "books the most important follow ups" },
};

const WEIGHT_LABEL = { 1: "1 routine", 2: "2", 3: "3 report review", 4: "4", 5: "5 abnormal report" };

function toApi(requests, slots) {
  return {
    free_slots: slots.map((s) => [toMinutes(s.start), toMinutes(s.end)]),
    requests: requests.map((r) => {
      const out = { id: r.id, name: r.name, duration: Number(r.duration), weight: Number(r.weight) };
      if (r.fixed) out.start = toMinutes(r.start);
      return out;
    }),
  };
}

function nextId(requests) {
  let n = requests.length;
  const used = new Set(requests.map((r) => r.id));
  let id;
  do {
    id = n < 26 ? String.fromCharCode(65 + n) : "R" + n;
    n++;
  } while (used.has(id));
  return id;
}

// Spread overlapping requests over lanes so each is visible.
function lanes(items) {
  const ends = [];
  return items.map((it) => {
    let lane = ends.findIndex((end) => end <= it.start);
    if (lane === -1) {
      lane = ends.length;
      ends.push(0);
    }
    ends[lane] = it.end;
    return { ...it, lane };
  });
}

function Timeline({ slots, items, from, to, booked, laneMode }) {
  const span = Math.max(1, to - from);
  const pct = (m) => ((m - from) / span) * 100;
  const placed = laneMode ? lanes([...items].sort((a, b) => a.start - b.start)) : items.map((i) => ({ ...i, lane: 0 }));
  const laneCount = Math.max(1, ...placed.map((p) => p.lane + 1));
  const hours = [];
  for (let h = Math.ceil(from / 60) * 60; h <= to; h += 60) hours.push(h);
  return (
    <div className="timeline" style={{ height: 30 + laneCount * 30 }}>
      {hours.map((h) => (
        <div key={h} className="tl-hour" style={{ left: pct(h) + "%" }}>
          <span>{clock(h)}</span>
        </div>
      ))}
      {slots.map(([a, b], i) => (
        <div key={i} className="tl-slot" style={{ left: pct(a) + "%", width: pct(b) - pct(a) + "%" }} />
      ))}
      {placed.map((it) => (
        <div
          key={it.id}
          className={"tl-item w" + Math.min(5, Math.max(1, Math.round(it.weight))) + (booked && !booked.has(it.id) ? " rejected" : "")}
          style={{ left: pct(it.start) + "%", width: Math.max(0.8, pct(it.end) - pct(it.start)) + "%", top: 24 + it.lane * 30 }}
          title={`${it.id} ${it.name || ""}  ${clock(it.start)}–${clock(it.end)}  weight ${it.weight}`}
        >
          {it.id}
        </div>
      ))}
    </div>
  );
}

export default function Followups() {
  const [slots, setSlots] = useState(EXAMPLE_SLOTS);
  const [requests, setRequests] = useState(EXAMPLE_REQUESTS);
  const [results, setResults] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState([]);

  const loadSaved = () => api.get("/followups").then(setSaved, () => {});
  useEffect(() => {
    loadSaved();
  }, []);

  function updateRequest(i, patch) {
    setRequests(requests.map((r, j) => (j === i ? { ...r, ...patch } : r)));
    setResults({});
  }
  function updateSlot(i, patch) {
    setSlots(slots.map((s, j) => (j === i ? { ...s, ...patch } : s)));
    setResults({});
  }

  async function plan(methods) {
    setBusy(true);
    setError(null);
    try {
      const body = toApi(requests, slots);
      const out = {};
      for (const method of methods) {
        const res = await api.post("/followups", { ...body, method });
        out[method] = res.bookings;
      }
      setResults(out);
      loadSaved();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const apiSlots = slots.map((s) => [toMinutes(s.start), toMinutes(s.end)]).filter(([a, b]) => a !== null && b !== null);
  const fixedItems = requests
    .filter((r) => r.fixed && r.start)
    .map((r) => ({ id: r.id, name: r.name, weight: Number(r.weight), start: toMinutes(r.start), end: toMinutes(r.start) + Number(r.duration) }));
  const allTimes = [...apiSlots.flat(), ...fixedItems.flatMap((i) => [i.start, i.end])];
  const from = allTimes.length ? Math.floor(Math.min(...allTimes) / 60) * 60 : 540;
  const to = allTimes.length ? Math.ceil(Math.max(...allTimes) / 60) * 60 : 720;
  const byId = Object.fromEntries(requests.map((r) => [r.id, r]));
  const methods = Object.keys(results);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Follow up booking</h1>
          <p className="muted">
            Follow up patients get a fixed time instead of waiting all day. Enter the doctor's free time and the requests, then
            let the planner choose.
          </p>
        </div>
      </div>
      <Notice kind="error" onClose={() => setError(null)}>{error}</Notice>

      <div className="fu-layout">
        <Card
          title="Doctor's free time"
          actions={<Button variant="secondary" size="sm" onClick={() => setSlots([...slots, { start: "12:00", end: "13:00" }])}>+ Slot</Button>}
        >
          {slots.length === 0 && <Empty>Add at least one free slot.</Empty>}
          {slots.map((s, i) => (
            <div className="fu-slot" key={i}>
              <input type="time" value={s.start} onChange={(e) => updateSlot(i, { start: e.target.value })} />
              <span>to</span>
              <input type="time" value={s.end} onChange={(e) => updateSlot(i, { end: e.target.value })} />
              <Button variant="ghost" onClick={() => { setSlots(slots.filter((_, j) => j !== i)); setResults({}); }} aria-label="Remove slot">×</Button>
            </div>
          ))}
          <div className="stack fu-buttons">
            <Button onClick={() => plan(["greedy", "dp"])} disabled={busy || !slots.length || !requests.length}>
              {busy ? "Planning…" : "Compare greedy and DP"}
            </Button>
            <div className="row">
              <Button variant="secondary" onClick={() => plan(["greedy"])} disabled={busy}>Greedy only</Button>
              <Button variant="secondary" onClick={() => plan(["dp"])} disabled={busy}>DP only</Button>
            </div>
            <Button variant="ghost" onClick={() => { setSlots(EXAMPLE_SLOTS); setRequests(EXAMPLE_REQUESTS); setResults({}); }}>
              Reset to the example day
            </Button>
          </div>
          <p className="muted small">Each plan is saved by the backend as today's bookings.</p>
        </Card>

        <Card
          title={`Requests (${requests.length})`}
          actions={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setRequests([...requests, { id: nextId(requests), name: "", fixed: true, start: "09:00", duration: 15, weight: 1 }])}
            >
              + Request
            </Button>
          }
        >
          <table className="fu-table">
            <thead>
              <tr><th>Id</th><th>Name</th><th>Time</th><th>Minutes</th><th>Importance</th><th></th></tr>
            </thead>
            <tbody>
              {requests.map((r, i) => (
                <tr key={r.id}>
                  <td><strong>{r.id}</strong></td>
                  <td><input value={r.name} onChange={(e) => updateRequest(i, { name: e.target.value })} placeholder="Name" /></td>
                  <td>
                    <div className="fu-time">
                      <select value={r.fixed ? "fixed" : "any"} onChange={(e) => updateRequest(i, { fixed: e.target.value === "fixed", start: r.start || "09:00" })}>
                        <option value="fixed">at</option>
                        <option value="any">any time</option>
                      </select>
                      {r.fixed && <input type="time" value={r.start} onChange={(e) => updateRequest(i, { start: e.target.value })} />}
                    </div>
                  </td>
                  <td><input type="number" min="5" max="120" step="5" value={r.duration} onChange={(e) => updateRequest(i, { duration: e.target.value })} /></td>
                  <td>
                    <select value={r.weight} onChange={(e) => updateRequest(i, { weight: Number(e.target.value) })}>
                      {[1, 2, 3, 4, 5].map((w) => <option key={w} value={w}>{WEIGHT_LABEL[w]}</option>)}
                    </select>
                  </td>
                  <td><Button variant="ghost" onClick={() => { setRequests(requests.filter((_, j) => j !== i)); setResults({}); }} aria-label="Remove request">×</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>

      <Card title="Requested times" className="spaced" actions={<span className="legend"><i className="lg-slot" /> doctor free</span>}>
        <Timeline slots={apiSlots} items={fixedItems} from={from} to={to} laneMode />
        <p className="muted small">Overlapping requests are drawn on separate lines. Darker means more important. "Any time" requests are not drawn here.</p>
      </Card>

      {methods.length > 0 && (
        <div className={"grid " + (methods.length === 2 ? "grid-2" : "")} style={{ marginTop: "1rem" }}>
          {methods.map((m) => {
            const bookings = results[m];
            const booked = new Set(bookings.map((b) => b.request_id));
            const weight = bookings.reduce((s, b) => s + b.weight, 0);
            const rejected = requests.filter((r) => !booked.has(r.id));
            const other = methods.find((x) => x !== m);
            const otherWeight = other ? results[other].reduce((s, b) => s + b.weight, 0) : null;
            return (
              <Card key={m} title={METHOD_INFO[m].title} className={"fu-result fu-" + m}>
                <p className="muted small">{METHOD_INFO[m].goal}</p>
                <div className="grid grid-3">
                  <div className="stat"><strong>{bookings.length}</strong><span>booked</span></div>
                  <div className={"stat" + (otherWeight !== null && weight > otherWeight ? " best" : "")}><strong>{weight}</strong><span>total importance</span></div>
                  <div className="stat"><strong>{rejected.length}</strong><span>not booked</span></div>
                </div>
                <Timeline
                  slots={apiSlots}
                  items={bookings.map((b) => ({ id: b.request_id, name: b.name, weight: b.weight, start: b.start, end: b.end }))}
                  from={from}
                  to={to}
                />
                <table>
                  <thead><tr><th>Time</th><th>Id</th><th>Name</th><th className="num">Importance</th></tr></thead>
                  <tbody>
                    {bookings.map((b) => (
                      <tr key={b.request_id}>
                        <td className="mono">{clock(b.start)}–{clock(b.end)}</td>
                        <td><strong>{b.request_id}</strong>{byId[b.request_id] && !byId[b.request_id].fixed && <span className="muted small"> (placed)</span>}</td>
                        <td>{b.name}</td>
                        <td className="num">{b.weight}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {rejected.length > 0 && (
                  <p className="muted small">Not booked: {rejected.map((r) => r.id + (r.name ? " " + r.name : "")).join(", ")}</p>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {methods.length === 2 && (
        <Notice kind="info">
          {results.greedy.length > results.dp.length
            ? "Greedy fits more patients by always taking the appointment that ends first. DP gives up some of them to keep the more important ones, which greedy cannot see because it ignores importance."
            : "On this input greedy and DP book the same number of patients."}
        </Notice>
      )}

      <Card title={`Saved plans today (${saved.length})`} className="spaced">
        {saved.length === 0 ? (
          <Empty>No plans saved yet.</Empty>
        ) : (
          <table>
            <thead><tr><th>#</th><th>Method</th><th>Saved at</th><th className="num">Bookings</th><th>Booked</th></tr></thead>
            <tbody>
              {[...saved].reverse().slice(0, 8).map((s) => (
                <tr key={s.id}>
                  <td>{s.id}</td>
                  <td>{s.method}</td>
                  <td>{new Date(s.created_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</td>
                  <td className="num">{s.data.length}</td>
                  <td className="small">{s.data.map((b) => b.request_id).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
