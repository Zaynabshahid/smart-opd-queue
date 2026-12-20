import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { Icon, LogoMark } from "./icons.jsx";

// Shared frame for every staff screen: a nav bar with one dropdown per area
// (OPD screens, Admin, ...) built from the routes. Screens marked bare (the
// hall TV) skip it. On the landing page the bar sits over the hero image and
// turns solid once the page scrolls.

function RouteLink({ route, className, onClick, children }) {
  return (
    <NavLink
      to={route.path}
      target={route.bare ? "_blank" : undefined}
      rel={route.bare ? "noreferrer" : undefined}
      className={({ isActive }) => className + (isActive ? " active" : "")}
      onClick={onClick}
    >
      {children}
    </NavLink>
  );
}

export function dashboardRoute(areas) {
  const all = areas.flatMap((a) => a.routes);
  return all.find((r) => r.dashboard) || all.find((r) => !r.bare) || null;
}

export default function Layout({ areas }) {
  const location = useLocation();
  const known = new Set(areas.flatMap((a) => a.routes.map((r) => r.path)));
  const onLanding = !known.has(location.pathname);
  const [scrolled, setScrolled] = useState(false);
  const [openGroup, setOpenGroup] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const navRef = useRef(null);
  const dashboard = dashboardRoute(areas);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // A new page starts at the top with every menu closed.
  useEffect(() => {
    setOpenGroup(null);
    setMenuOpen(false);
    window.scrollTo(0, 0);
  }, [location.pathname]);

  useEffect(() => {
    function onClick(e) {
      if (navRef.current && !navRef.current.contains(e.target)) {
        setOpenGroup(null);
        setMenuOpen(false);
      }
    }
    function onKey(e) {
      if (e.key === "Escape") {
        setOpenGroup(null);
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  const clear = onLanding && !scrolled && !menuOpen;
  const navClass = ["nav", onLanding && "nav-over", clear ? "nav-clear" : "nav-solid"].filter(Boolean).join(" ");
  const groupActive = (area) => area.routes.some((r) => r.path === location.pathname);

  return (
    <div className="app">
      <header className={navClass} ref={navRef}>
        <div className="nav-inner">
          <Link to="/" className="brand" aria-label="Smart OPD Queue, home">
            <LogoMark /> Smart OPD Queue
          </Link>

          <nav className="nav-links" aria-label="Main">
            {areas.map((area) => {
              const open = openGroup === area.name;
              return (
                <div className="nav-group" key={area.name}>
                  <button
                    type="button"
                    className={"nav-trigger" + (groupActive(area) ? " active" : "")}
                    aria-expanded={open}
                    aria-haspopup="true"
                    onClick={() => setOpenGroup(open ? null : area.name)}
                  >
                    {area.title || area.name}
                    <Icon name="chevron" className="chevron" />
                  </button>
                  <div className={"nav-menu" + (open ? " open" : "")} role="menu">
                    {area.routes
                      .filter((r) => r.nav !== false)
                      .map((r) => (
                        <RouteLink key={r.path} route={r} className="nav-menu-link" onClick={() => setOpenGroup(null)}>
                          <Icon name={r.icon} />
                          <div>
                            <strong>{r.title}</strong>
                            <span>{r.description}</span>
                          </div>
                        </RouteLink>
                      ))}
                  </div>
                </div>
              );
            })}
          </nav>

          {dashboard && (
            <Link to={dashboard.path} className="btn btn-primary btn-sm nav-cta">
              Open dashboard
            </Link>
          )}

          <button
            type="button"
            className={"nav-burger" + (menuOpen ? " open" : "")}
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(!menuOpen)}
          >
            <span /><span /><span />
          </button>
        </div>

        <div className={"nav-mobile" + (menuOpen ? " open" : "")}>
          <div className="nav-mobile-inner">
            {areas.map((area) => (
              <div className="nav-mobile-group" key={area.name}>
                <div className="nav-mobile-label">{area.title || area.name}</div>
                {area.routes
                  .filter((r) => r.nav !== false)
                  .map((r) => (
                    <RouteLink key={r.path} route={r} className="nav-menu-link" onClick={() => setMenuOpen(false)}>
                      <Icon name={r.icon} />
                      <div>
                        <strong>{r.title}</strong>
                        <span>{r.description}</span>
                      </div>
                    </RouteLink>
                  ))}
              </div>
            ))}
            {dashboard && (
              <Link to={dashboard.path} className="btn btn-primary" onClick={() => setMenuOpen(false)}>
                Open dashboard
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className={onLanding ? "landing-main" : "page"}>
        <Outlet />
      </main>
    </div>
  );
}
