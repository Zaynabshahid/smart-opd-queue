// Admin pages (Member 2). Picked up automatically by main.jsx.
// icon names an icon in components/icons.jsx; dashboard and cta are used by the nav and landing page.
import "./admin.css";
import LiveQueue from "./LiveQueue.jsx";
import Simulation from "./Simulation.jsx";
import Charts from "./Charts.jsx";

export default {
  name: "admin",
  title: "Admin",
  order: 2,
  routes: [
    { path: "/admin/live", icon: "live", dashboard: true, title: "Live queue", element: <LiveQueue />, description: "Queue length per department and each doctor's load, live." },
    { path: "/admin/simulate", icon: "simulate", cta: "secondary", title: "Simulation", element: <Simulation />, description: "Run an OPD day through all five strategies." },
    { path: "/admin/charts", icon: "charts", title: "Charts", element: <Charts />, description: "Strategies as the day gets busier, and greedy and LPT against the optimum." },
  ],
};
