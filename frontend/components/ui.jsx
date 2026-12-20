// Small shared building blocks so every screen looks the same.
import { PRIORITIES } from "./format.js";

export function Card({ title, actions, children, className = "" }) {
  return (
    <section className={"card " + className}>
      {(title || actions) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Button({ variant = "primary", size, className = "", ...props }) {
  return <button className={["btn", "btn-" + variant, size && "btn-" + size, className].filter(Boolean).join(" ")} {...props} />;
}

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

export function Notice({ kind = "info", children, onClose }) {
  if (!children) return null;
  return (
    <div className={"notice notice-" + kind} role={kind === "error" ? "alert" : "status"}>
      <span>{children}</span>
      {onClose && (
        <button className="notice-close" onClick={onClose} aria-label="Dismiss">
          ×
        </button>
      )}
    </div>
  );
}

export function PriorityBadge({ level, urdu = false }) {
  if (!level) return <span className="badge badge-none">Not triaged</span>;
  const p = PRIORITIES[level - 1];
  return (
    <span className={"badge badge-p" + level}>
      {level} · {p.en}
      {urdu && <span className="urdu"> {p.ur}</span>}
    </span>
  );
}

export function LiveDot({ connected }) {
  return (
    <span className={"live " + (connected ? "on" : "off")} title={connected ? "Live updates on" : "Reconnecting"}>
      <span className="dot" /> {connected ? "Live" : "Reconnecting"}
    </span>
  );
}

export function Empty({ children }) {
  return <p className="empty">{children}</p>;
}
