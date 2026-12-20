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

  const latest = callout || (state && state.recent_calls[0]) || null;

  return (
    <div className="hall">
      <header className="hall-top">
        <div>
          <div className="hall-title">Outpatient Department</div>
          <div className="hall-title urdu">او پی ڈی · بیرونی مریضوں کا شعبہ</div>
        </div>
        <div className="hall-top-right">
          {!sound && (
            <button className="hall-sound" onClick={() => { setSound(true); chime(); }}>
              🔔 Tap to turn on sound
            </button>
          )}
          <span className={"hall-link " + (connected ? "on" : "off")}>{connected ? "● Live" : "● Reconnecting…"}</span>
          <Clock />
        </div>
      </header>

      <section className={"hall-callout" + (callout ? " flash" : "")} key={callout ? callout.key : "idle"}>
        {latest ? (
          <>
            <div className="callout-label">
              Now calling <span className="urdu">اب باری ہے</span>
            </div>
            <div className="callout-main">
              <span className="callout-word">Token <span className="urdu">ٹوکن</span></span>
              <span className="callout-token">{latest.token}</span>
              <span className="callout-arrow">→</span>
              <span className="callout-word">Room <span className="urdu">کمرہ</span></span>
              <span className="callout-room">{latest.room}</span>
            </div>
          </>
        ) : (
          <div className="callout-label">
            Please wait for your token number <span className="urdu">براہ کرم اپنے ٹوکن نمبر کا انتظار کریں</span>
          </div>
        )}
      </section>

      {!state ? (
        <div className="hall-loading">Connecting to the OPD…</div>
      ) : (
        <div className="hall-body">
          <section className="hall-rooms">
            {state.rooms.map((r) => {
              const d = deptLabel(r.department);
              return (
                <div className={"hall-room " + r.status} key={r.room}>
                  <div className="hall-room-head">
                    <span>Room {r.room} <span className="urdu">کمرہ</span></span>
                    <span>{d.en} <span className="urdu">{d.ur}</span></span>
                  </div>
                  <div className="hall-room-token">{r.token ?? "-"}</div>
                  <div className="hall-room-status">
                    {r.status === "busy" ? <>With doctor <span className="urdu">ڈاکٹر کے پاس</span></> : <>Free <span className="urdu">فارغ</span></>}
                  </div>
                </div>
              );
            })}
          </section>

          <section className="hall-next">
            <h2>Next <span className="urdu">اگلے مریض</span></h2>
            <div className="hall-next-grid">
              {Object.entries(state.next_up).map(([dept, list]) => {
                const d = deptLabel(dept);
                return (
                  <div className="hall-dept" key={dept}>
                    <div className="hall-dept-name">{d.en} <span className="urdu">{d.ur}</span></div>
                    {list.length === 0 ? (
                      <div className="hall-none">No one waiting</div>
                    ) : (
                      list.map((p) => (
                        <div className="hall-next-row" key={p.token}>
                          <span className="hall-next-token">{p.token}</span>
                          <span className="hall-next-wait">~{mins(p.est_wait_mins)}</span>
                        </div>
                      ))
                    )}
                  </div>
                );
              })}
            </div>
            <div className="hall-foot">
              <span>
                Recently called <span className="urdu">حال ہی میں بلائے گئے</span>:{" "}
                {state.recent_calls.length === 0 ? "-" : state.recent_calls.map((c) => `${c.token}→${c.room}`).join("   ")}
              </span>
              <span>
                Waiting for triage <span className="urdu">نرس کے منتظر</span>: <strong>{state.awaiting_triage}</strong>
              </span>
            </div>
          </section>
        </div>
      )}
      <footer className="hall-note">
        Estimated times can change: urgent patients are seen first. <span className="urdu">اندازاً وقت بدل سکتا ہے، نازک مریض پہلے دیکھے جاتے ہیں</span>
      </footer>
    </div>
  );
}
