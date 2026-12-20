import { NavLink, Outlet } from "react-router-dom";

// Shared frame for every staff screen: a top bar with one group of links per
// area (opd, admin, ...). Screens marked bare (the hall TV) skip it.
export default function Layout({ areas }) {
  return (
    <div className="app">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <span className="brand-mark">+</span> Smart OPD Queue
        </NavLink>
        <nav>
          {areas.map((area) => (
            <div className="nav-group" key={area.name}>
              <span className="nav-label">{area.name}</span>
              {area.routes
                .filter((r) => r.nav !== false)
                .map((r) => (
                  <NavLink
                    key={r.path}
                    to={r.path}
                    target={r.bare ? "_blank" : undefined}
                    className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}
                  >
                    {r.title}
                  </NavLink>
                ))}
            </div>
          ))}
        </nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
    </div>
  );
}
