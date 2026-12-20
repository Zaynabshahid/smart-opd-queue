// Simple line icons drawn as inline SVG. They take their colour from the text.
const PATHS = {
  token: (
    <>
      <path d="M4 7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4z" />
      <path d="M10 9h4M10 13h4" />
    </>
  ),
  triage: (
    <>
      <path d="M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.6-7 10-7 10z" />
      <path d="M8 12h2l1-2 2 4 1-2h2" />
    </>
  ),
  doctor: (
    <>
      <circle cx="12" cy="7" r="3.5" />
      <path d="M5 21v-1.5A5.5 5.5 0 0 1 10.5 14h3a5.5 5.5 0 0 1 5.5 5.5V21" />
      <path d="M12 16v3M10.5 17.5h3" />
    </>
  ),
  hall: (
    <>
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <path d="M8 20h8M12 16v4M8 10h3M14 8.5v3" />
    </>
  ),
  live: (
    <>
      <path d="M4 19V9M10 19V5M16 19v-7M22 19H2" />
    </>
  ),
  simulate: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M10 8.5v7l5.5-3.5z" />
    </>
  ),
  charts: (
    <>
      <path d="M3 20h18" />
      <path d="M4 16l5-5 4 3 7-7" />
      <path d="M16 7h4v4" />
    </>
  ),
  bottleneck: (
    <>
      <path d="M4 5h16l-6 7v6l-4 2v-8z" />
    </>
  ),
  followups: (
    <>
      <rect x="3.5" y="5" width="17" height="15" rx="2" />
      <path d="M3.5 10h17M8 3v4M16 3v4M9 15l2 2 4-4" />
    </>
  ),
  heap: (
    <>
      <circle cx="12" cy="5" r="2.2" />
      <circle cx="7" cy="12" r="2.2" />
      <circle cx="17" cy="12" r="2.2" />
      <circle cx="4.5" cy="19" r="2" />
      <circle cx="9.5" cy="19" r="2" />
      <path d="M10.6 6.6 8.3 10.2M13.4 6.6l2.3 3.6M6.2 14l-1 3M7.9 14l1 3" />
    </>
  ),
  strategy: (
    <>
      <path d="M4 6h10M4 12h16M4 18h7" />
      <circle cx="17" cy="6" r="2" />
      <circle cx="14" cy="18" r="2" />
    </>
  ),
  assign: (
    <>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="6" cy="18" r="2.5" />
      <path d="M8.5 6H13a3 3 0 0 1 3 3v6a3 3 0 0 0 3 3h1M8.5 18H20M17 15l3 3-3 3" />
    </>
  ),
  flow: (
    <>
      <circle cx="4.5" cy="12" r="2" />
      <circle cx="19.5" cy="12" r="2" />
      <circle cx="12" cy="6" r="2" />
      <circle cx="12" cy="18" r="2" />
      <path d="M6.3 11l4-3.8M6.3 13l4 3.8M13.7 7.2l4 3.8M13.7 16.8l4-3.8" />
    </>
  ),
  parchi: (
    <>
      <path d="M6 3h9l4 4v14H6z" />
      <path d="M15 3v4h4M9 11h7M9 15h7M9 19h4" />
    </>
  ),
  lab: (
    <>
      <path d="M9 3h6M10 3v6L5 19a1.5 1.5 0 0 0 1.3 2h11.4A1.5 1.5 0 0 0 19 19l-5-10V3" />
      <path d="M7.5 15h9" />
    </>
  ),
  pharmacy: (
    <>
      <rect x="3" y="8.5" width="18" height="7" rx="3.5" transform="rotate(-45 12 12)" />
      <path d="M9.5 9.5l5 5" />
    </>
  ),
  arrow: <path d="M5 12h14M13 6l6 6-6 6" />,
  chevron: <path d="M6 9l6 6 6-6" />,
};

export function Icon({ name, className = "icon", label }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={label ? undefined : "true"}
      role={label ? "img" : undefined}
      aria-label={label}
    >
      {PATHS[name] || PATHS.token}
    </svg>
  );
}

// Logo: a rounded square in the brand colour with a cream cross and a golden sun.
export function LogoMark({ className = "brand-mark" }) {
  return (
    <svg className={className} viewBox="0 0 34 34" aria-hidden="true">
      <rect width="34" height="34" rx="10" fill="#3E5A55" />
      <circle cx="25.5" cy="8.5" r="3.4" fill="#C99A4B" />
      <path d="M14.5 9h5v5.5H25v5h-5.5V25h-5v-5.5H9v-5h5.5z" fill="#F4EAD5" />
    </svg>
  );
}
