import { Link } from "react-router-dom";

import "./landing.css";
import { Icon, LogoMark } from "./icons.jsx";

// Landing page. Every link here comes from the routes in pages/*/routes.jsx,
// found by the small icon, cta and dashboard fields on each route, so no page
// address is written twice.

// Order of the feature cards, by route icon. Routes not listed come last.
const FEATURE_ORDER = ["token", "triage", "doctor", "hall", "live", "simulate", "charts", "bottleneck", "followups"];

const PROBLEMS = [
  { icon: "parchi", title: "Parchi counter", text: "A long line just to get a slip of paper, before anyone has looked at the patient." },
  { icon: "doctor", title: "Doctor's room", text: "Strict arrival order, so a serious case can wait behind a routine follow up." },
  { icon: "lab", title: "Lab", text: "Another line for tests, with no idea how long the reports will take." },
  { icon: "pharmacy", title: "Pharmacy", text: "One more queue at the end of the day, when everyone arrives at once." },
];

const STEPS = [
  { icon: "token", title: "Get a token", text: "The receptionist enters a name and department and hands over a token number." },
  { icon: "triage", title: "Triage", text: "A nurse sets how urgent the patient is, from 1 critical to 5 follow up." },
  { icon: "doctor", title: "Call next", text: "The doctor presses one button. The queue engine decides who goes in." },
  { icon: "hall", title: "Hall screen", text: "The waiting hall TV shows the token and room at once, in Urdu and English." },
];

const ALGORITHMS = [
  { icon: "heap", title: "Heap priority queue", text: "A binary heap written from scratch keeps every queue fast: O(log n) to add or call a patient.", link: "live" },
  { icon: "strategy", title: "Scheduling strategies", text: "FCFS, shortest job first, priority, priority with aging and Smith's rule, compared on the same day.", link: "simulate" },
  { icon: "assign", title: "Doctor assignment", text: "Greedy list scheduling and LPT, checked against brute force and their 2x and 4/3 bounds.", link: "charts" },
  { icon: "flow", title: "Max flow bottleneck", text: "Edmonds Karp finds the most patients per hour and the stage that holds the OPD back.", link: "bottleneck" },
  { icon: "followups", title: "Follow up planning", text: "Activity selection books the most follow ups, weighted interval DP the most important ones.", link: "followups" },
];

function PageLink({ route, className, children }) {
  if (!route) return <div className={className}>{children}</div>;
  return (
    <Link to={route.path} className={className} target={route.bare ? "_blank" : undefined} rel={route.bare ? "noreferrer" : undefined}>
      {children}
    </Link>
  );
}

export default function Home({ areas }) {
  const routes = areas.flatMap((a) => a.routes.filter((r) => r.nav !== false).map((r) => ({ ...r, area: a })));
  const byIcon = Object.fromEntries(routes.map((r) => [r.icon, r]));
  const primary = routes.find((r) => r.cta === "primary");
  const secondary = routes.find((r) => r.cta === "secondary");
  const rank = (r) => (FEATURE_ORDER.includes(r.icon) ? FEATURE_ORDER.indexOf(r.icon) : FEATURE_ORDER.length);
  const features = [...routes].sort((a, b) => rank(a) - rank(b));

  return (
    <div className="landing">
      <section className="hero">
        <img className="hero-image" src="/images/hospital-hero.png" alt="A hospital among trees in warm afternoon light" />
        <div className="hero-shade" />
        <div className="hero-content">
          <p className="hero-label">Smart OPD Queue System</p>
          <h1 className="hero-title">Shorter Queues, Fairer Care</h1>
          <p className="hero-sub">
            A token, triage and calling system for government hospital OPDs in Pakistan, so urgent patients are seen first and
            everyone knows how long they will wait.
          </p>
          <div className="hero-actions">
            {primary && (
              <Link to={primary.path} className="btn btn-primary btn-lg">
                Open OPD screens <Icon name="arrow" className="icon icon-sm" />
              </Link>
            )}
            {secondary && (
              <Link to={secondary.path} className="btn btn-outline-light btn-lg">
                Run simulation
              </Link>
            )}
          </div>
        </div>
      </section>

      <section className="band band-sand">
        <div className="band-inner">
          <div className="section-head">
            <p className="eyebrow">The problem</p>
            <h2 className="section-title">Four queues for one visit</h2>
            <p className="section-lead">
              In a busy OPD a patient stands in line again and again, and every line is served in arrival order.
            </p>
          </div>
          <div className="problem-grid">
            {PROBLEMS.map((p) => (
              <div className="problem-card" key={p.title}>
                <span className="icon-badge icon-badge-warm"><Icon name={p.icon} /></span>
                <h3>{p.title}</h3>
                <p>{p.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="band" id="features">
        <div className="band-inner">
          <div className="section-head">
            <p className="eyebrow">What the system does</p>
            <h2 className="section-title">One system from the gate to the doctor</h2>
            <p className="section-lead">Every screen below is live. Open one to try it with the running backend.</p>
          </div>
          <div className="feature-grid">
            {features.map((r) => (
              <PageLink key={r.path} route={r} className="feature-card">
                <span className="icon-badge"><Icon name={r.icon} /></span>
                <span className="feature-area">{r.area.title || r.area.name}</span>
                <h3>{r.title}</h3>
                <p>{r.description}</p>
                <span className="feature-more">
                  {r.bare ? "Opens full screen" : "Open"} <Icon name="arrow" className="icon icon-sm" />
                </span>
              </PageLink>
            ))}
          </div>
        </div>
      </section>

      <section className="band band-soft">
        <div className="band-inner">
          <div className="section-head">
            <p className="eyebrow">How it works</p>
            <h2 className="section-title">Four steps, no shouting in the hall</h2>
          </div>
          <ol className="steps">
            {STEPS.map((s, i) => (
              <li className="step" key={s.title}>
                <PageLink route={byIcon[s.icon]} className="step-link">
                  <span className="step-number">{i + 1}</span>
                  <span className="icon-badge"><Icon name={s.icon} /></span>
                  <h3>{s.title}</h3>
                  <p>{s.text}</p>
                </PageLink>
              </li>
            ))}
          </ol>
          <p className="steps-note">The nurse decides how urgent a patient is. The software only orders the queue.</p>
        </div>
      </section>

      <section className="band">
        <div className="band-inner">
          <div className="section-head">
            <p className="eyebrow">Algorithms behind it</p>
            <h2 className="section-title">Built on classic algorithms</h2>
            <p className="section-lead">Each part is written from scratch, tested against brute force and measured.</p>
          </div>
          <div className="algo-grid">
            {ALGORITHMS.map((a) => (
              <PageLink key={a.title} route={byIcon[a.link]} className="algo-card">
                <span className="icon-badge icon-badge-sky"><Icon name={a.icon} /></span>
                <h3>{a.title}</h3>
                <p>{a.text}</p>
              </PageLink>
            ))}
          </div>
        </div>
      </section>

      <footer className="footer">
        <div className="footer-inner">
          <div className="footer-brand">
            <div className="footer-name"><LogoMark /> Smart OPD Queue</div>
            <p>CS-251 Design and Analysis of Algorithms, NUST SEECS</p>
            <p className="footer-small">A semester project. The nurse decides urgency, the software only orders the queue.</p>
          </div>
          {areas.map((area) => (
            <div className="footer-col" key={area.name}>
              <h3>{area.title || area.name}</h3>
              <ul>
                {area.routes
                  .filter((r) => r.nav !== false)
                  .map((r) => (
                    <li key={r.path}>
                      <PageLink route={r} className="footer-link">{r.title}</PageLink>
                    </li>
                  ))}
              </ul>
            </div>
          ))}
        </div>
      </footer>
    </div>
  );
}
