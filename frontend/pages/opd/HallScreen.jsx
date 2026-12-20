import { useEffect, useRef, useState } from "react";

import { capitalise, mins } from "../../components/format.js";
import { useDisplayFeed } from "../../components/useLive.js";

// Waiting hall TV. Everything comes from the /ws/display feed: the first
// message is a full snapshot and every later one carries the full new state.
// Token numbers only, never names.

const DEPT_UR = {
  medicine: "میڈیسن",
  eye: "آنکھ",
  children: "بچے",
  gynaecology: "گائنی",
};

// How many next tokens to show per department.
const NEXT_SHOWN = 5;

function deptLabel(dept) {
  return { en: capitalise(dept), ur: DEPT_UR[dept] || "" };
}

function chime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [880, 660].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = freq;
      osc.connect(gain);
      gain.connect(ctx.destination);
      const t = ctx.currentTime + i * 0.35;
      gain.gain.setValueAtTime(0.0001, t);
      gain.gain.exponentialRampToValueAtTime(0.3, t + 0.03);
      gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.6);
      osc.start(t);
      osc.stop(t + 0.65);
    });
  } catch {
    /* no audio available */
  }
}

function announce(token, room) {
  if (!window.speechSynthesis) return;
  const say = new SpeechSynthesisUtterance(`Token ${token}, please go to room ${room}.`);
  say.rate = 0.9;
  window.speechSynthesis.speak(say);
}

function Clock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return <span className="hall-clock">{now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>;
}

// English as the main line, Urdu just below it, smaller and softer.
function Bi({ en, ur, className = "" }) {
  return (
    <span className={"bi " + className}>
      <span className="bi-en">{en}</span>
      {ur && <span className="bi-ur urdu">{ur}</span>}
    </span>
  );
}

function SpeakerIcon() {
  return (
    <svg viewBox="0 0 24 24" className="hall-speaker" aria-hidden="true">
      <path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z" fill="currentColor" />
      <path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export default function HallScreen() {
  const [state, setState] = useState(null);
  const [callout, setCallout] = useState(null);
  const [sound, setSound] = useState(false);
  const soundRef = useRef(sound);
  soundRef.current = sound;

  const connected = useDisplayFeed((msg) => {
    if (msg.state) setState(msg.state);
    if (msg.type === "called") {
      setCallout({ ...msg.event, key: Date.now() });
      if (soundRef.current) {
        chime();
        setTimeout(() => announce(msg.event.token, msg.event.room), 800);
      }
    }
  });

  useEffect(() => {
    if (!callout) return;
    const id = setTimeout(() => setCallout(null), 12000);
    return () => clearTimeout(id);
  }, [callout]);

  const rooms = state ? state.rooms : [];
  // Up to 6 rooms sit in one row, more are split evenly over two rows.
  const columns = rooms.length <= 6 ? Math.max(1, rooms.length) : Math.ceil(rooms.length / 2);
  const waitingDepts = state ? Object.entries(state.next_up).filter(([, list]) => list.length > 0) : [];

  return (
    <div className={"hall" + (callout ? " is-calling" : "")}>
      <header className="hall-top">
        <div className="hall-heading">
          <Bi className="hall-title" en="Outpatient Department" ur="او پی ڈی · بیرونی مریضوں کا شعبہ" />
        </div>
        <div className="hall-top-right">
          {!sound ? (
            <button className="hall-sound" onClick={() => { setSound(true); chime(); }}>
              <SpeakerIcon /> Tap to turn on sound
            </button>
          ) : (
            <span className="hall-sound-on" title="Sound is on" aria-label="Sound is on">
              <SpeakerIcon />
            </span>
          )}
          <span className={"hall-link " + (connected ? "on" : "off")}>
            <span className="hall-link-dot" /> {connected ? "Live" : "Reconnecting…"}
          </span>
          <Clock />
        </div>
      </header>

      <section className={"hall-callout" + (callout ? " called flash" : " idle")} key={callout ? callout.key : "idle"}>
        {callout ? (
          <>
            <Bi className="callout-label" en="Now calling" ur="اب باری ہے" />
            <div className="callout-main">
              <div className="callout-part">
                <Bi className="callout-word" en="Token" ur="ٹوکن" />
                <span className="callout-token">{callout.token}</span>
              </div>
              <span className="callout-arrow" aria-hidden="true">→</span>
              <div className="callout-part">
                <Bi className="callout-word" en="Room" ur="کمرہ" />
                <span className="callout-room">{callout.room}</span>
              </div>
            </div>
          </>
        ) : (
          <Bi className="callout-wait" en="Please wait for your token number" ur="براہ کرم اپنے ٹوکن نمبر کا انتظار کریں" />
        )}
      </section>

      {!state ? (
        <div className="hall-loading">Connecting to the OPD…</div>
      ) : (
        <main className="hall-body">
          <section className="hall-rooms" style={{ "--hall-cols": columns }}>
            {rooms.map((r) => {
              const d = deptLabel(r.department);
              const busy = r.status === "busy" && r.token != null;
              return (
                <div className={"hall-room " + (busy ? "busy" : "idle")} key={r.room}>
                  <div className="hall-room-head">
                    <Bi className="hall-room-no" en={`Room ${r.room}`} ur="کمرہ" />
                    <Bi className="hall-room-dept" en={d.en} ur={d.ur} />
                  </div>
                  <div className="hall-room-main">
                    {busy ? (
                      <>
                        <span className="hall-room-token">{r.token}</span>
                        <Bi className="hall-room-status" en="With doctor" ur="ڈاکٹر کے پاس" />
                      </>
                    ) : (
                      <Bi className="hall-room-free" en="Free" ur="فارغ" />
                    )}
                  </div>
                </div>
              );
            })}
          </section>

          <section className="hall-next">
            <div className="hall-next-head">
              <Bi className="hall-section-title" en="Next" ur="اگلے مریض" />
              <Bi
                className="hall-note"
                en="Estimated times can change: urgent patients are seen first."
                ur="اندازاً وقت بدل سکتا ہے، نازک مریض پہلے دیکھے جاتے ہیں"
              />
            </div>
            {waitingDepts.length === 0 ? (
              <div className="hall-none">
                <Bi en="No one is waiting right now" ur="اس وقت کوئی انتظار میں نہیں" />
              </div>
            ) : (
              <div className="hall-next-grid">
                {waitingDepts.map(([dept, list]) => {
                  const d = deptLabel(dept);
                  return (
                    <div className="hall-dept" key={dept}>
                      <Bi className="hall-dept-name" en={d.en} ur={d.ur} />
                      <div className="hall-pills">
                        {list.slice(0, NEXT_SHOWN).map((p) => (
                          <span className="hall-pill" key={p.token}>
                            <span className="hall-pill-token">{p.token}</span>
                            <span className="hall-pill-wait">~{mins(p.est_wait_mins)}</span>
                          </span>
                        ))}
                        {list.length > NEXT_SHOWN && <span className="hall-more">+{list.length - NEXT_SHOWN}</span>}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </main>
      )}

      <footer className="hall-foot">
        <div className="hall-foot-item">
          <Bi className="hall-foot-label" en="Recently called" ur="حال ہی میں بلائے گئے" />
          <div className="hall-pills">
            {!state || state.recent_calls.length === 0 ? (
              <span className="hall-foot-empty">-</span>
            ) : (
              state.recent_calls.map((c, i) => (
                <span className="hall-pill small" key={`${c.token}-${c.room}-${i}`}>
                  <span className="hall-pill-token">{c.token}</span>
                  <span className="hall-pill-wait">→ {c.room}</span>
                </span>
              ))
            )}
          </div>
        </div>
        <div className="hall-foot-item">
          <Bi className="hall-foot-label" en="Waiting for triage" ur="نرس کے منتظر" />
          <strong className="hall-foot-count">{state ? state.awaiting_triage : "-"}</strong>
        </div>
      </footer>
    </div>
  );
}
