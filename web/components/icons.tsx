type P = { size?: number; className?: string };

const base = (size = 24) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
});

export const ArrowRight = ({ size = 20, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </svg>
);

export const Play = ({ size = 22, className }: P) => (
  <svg {...base(size)} className={className}>
    <circle cx="12" cy="12" r="9.5" />
    <path d="M10 8.5v7l5.5-3.5z" />
  </svg>
);

export const Chat = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M21 12a8.5 8.5 0 0 1-12.6 7.4L3 21l1.6-5.2A8.5 8.5 0 1 1 21 12Z" />
    <path d="M8 10.5h8M8 14h5" />
  </svg>
);

export const Quote = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M6 2.5h9l4 4v15H6z" />
    <path d="M15 2.5v4h4M9 11h7M9 14.5h7M12 18h4" />
  </svg>
);

export const FileScan = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M3 7V4.5A1.5 1.5 0 0 1 4.5 3H7M17 3h2.5A1.5 1.5 0 0 1 21 4.5V7M21 17v2.5a1.5 1.5 0 0 1-1.5 1.5H17M7 21H4.5A1.5 1.5 0 0 1 3 19.5V17" />
    <path d="M7.5 9h9M7.5 12h9M7.5 15h5" />
  </svg>
);

export const Radar = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <circle cx="11" cy="11" r="7" />
    <path d="m20 20-3.5-3.5M8 11h6M11 8v6" />
  </svg>
);

export const Star = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z" />
  </svg>
);

export const Target = ({ size = 28, className }: P) => (
  <svg {...base(size)} className={className}>
    <circle cx="12" cy="12" r="8.5" />
    <circle cx="12" cy="12" r="4.5" />
    <path d="M12 12 20 4M16.5 4H20v3.5" />
  </svg>
);

export const Upload = ({ size = 22, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M12 15V4M7 8.5 12 4l5 4.5M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15" />
  </svg>
);

export const Check = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className} strokeWidth={2.4}>
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </svg>
);

export const Copy = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className}>
    <rect x="8" y="8" width="12.5" height="12.5" rx="2" />
    <path d="M15.5 8V5a1.5 1.5 0 0 0-1.5-1.5H5A1.5 1.5 0 0 0 3.5 5v9A1.5 1.5 0 0 0 5 15.5h3" />
  </svg>
);

export const Download = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M12 4v11M7 10.5l5 4.5 5-4.5M4 19.5h16" />
  </svg>
);

export const Refresh = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M20 11a8 8 0 0 0-14.6-4.5M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5M20 20v-4h-4" />
  </svg>
);

export const Shield = ({ size = 22, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.4 7.5 9.5 4.3-1.1 7.5-4.9 7.5-9.5V6z" />
    <path d="m9 12 2.2 2.2L15.5 10" />
  </svg>
);

export const Globe = ({ size = 20, className }: P) => (
  <svg {...base(size)} className={className}>
    <circle cx="12" cy="12" r="9" />
    <path d="M3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3Z" />
  </svg>
);

export const Clock = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3 2" />
  </svg>
);

export const Calendar = ({ size = 18, className }: P) => (
  <svg {...base(size)} className={className}>
    <rect x="3.5" y="5" width="17" height="15" rx="2" />
    <path d="M3.5 10h17M8 3v4M16 3v4" />
  </svg>
);

export const Euro = ({ size = 22, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M17.5 6.5A7 7 0 1 0 17.5 17.5M4 10h9M4 14h9" />
  </svg>
);

export const Menu = ({ size = 26, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M4 7h16M4 12h16M4 17h16" />
  </svg>
);

export const Close = ({ size = 26, className }: P) => (
  <svg {...base(size)} className={className}>
    <path d="M6 6l12 12M18 6 6 18" />
  </svg>
);

/** Brand mark: a head in profile with a spark where the idea lives. */
export const HeadSpark = ({ size = 44, className }: P) => (
  <svg width={size} height={size} viewBox="0 0 48 48" className={className} aria-hidden>
    <defs>
      <linearGradient id="skHead" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stopColor="#ff8a1f" />
        <stop offset="1" stopColor="#ff3d00" />
      </linearGradient>
    </defs>
    <path
      fill="url(#skHead)"
      d="M25 4C14.5 4 7 11.6 7 21.4c0 4.6 1.7 8.2 4.4 11V44h15.2v-5.2h5.2c2.5 0 4.4-2 4.4-4.4v-5.1l3.6-1.3c.9-.3 1.2-1.4.6-2.1L37 20.6C36.3 11.3 31.6 4 25 4Z"
    />
    <path
      fill="#fff"
      d="m22.5 11.5 1.9 5.2 5.2 1.9-5.2 1.9-1.9 5.2-1.9-5.2-5.2-1.9 5.2-1.9zM29.5 24l.9 2.4 2.4.9-2.4.9-.9 2.4-.9-2.4-2.4-.9 2.4-.9z"
    />
  </svg>
);
