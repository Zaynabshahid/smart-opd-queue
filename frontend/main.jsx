// Entry point. Every pages/<area>/routes.jsx is picked up automatically, so
// each member adds screens inside their own folder without touching this file.
import React from "react";
import ReactDOM from "react-dom/client";
import { HashRouter, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout.jsx";
import Home from "./components/Home.jsx";
import "./components/theme.css";

const areas = Object.values(import.meta.glob("./pages/*/routes.jsx", { eager: true }))
  .map((module) => module.default)
  .sort((a, b) => a.order - b.order);

function App() {
  return (
    <HashRouter>
      <Routes>
        {areas.flatMap((area) =>
          area.routes
            .filter((r) => r.bare)
            .map((r) => <Route key={r.path} path={r.path} element={r.element} />)
        )}
        <Route element={<Layout areas={areas} />}>
          <Route path="/" element={<Home areas={areas} />} />
          {areas.flatMap((area) =>
            area.routes
              .filter((r) => !r.bare)
              .map((r) => <Route key={r.path} path={r.path} element={r.element} />)
          )}
          <Route path="*" element={<Home areas={areas} />} />
        </Route>
      </Routes>
    </HashRouter>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
