import { Link } from "react-router-dom";

export default function Home({ areas }) {
  return (
    <div className="home">
      <h1>Smart OPD Queue</h1>
      <p className="muted">
        Tokens, triage, calling patients and the hall screen for a government hospital outpatient
        department. The nurse sets how urgent a patient is. The system only orders the queue.
      </p>
      {areas.map((area) => (
        <section key={area.name}>
          <h2>{area.title || area.name}</h2>
          <div className="tiles">
            {area.routes
              .filter((r) => r.nav !== false)
              .map((r) => (
                <Link key={r.path} to={r.path} className="tile" target={r.bare ? "_blank" : undefined}>
                  <strong>{r.title}</strong>
                  <span>{r.description}</span>
                </Link>
              ))}
          </div>
        </section>
      ))}
    </div>
  );
}
