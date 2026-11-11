const Logo = ({ dark = false }) => (
  <a href="#top" className="flex items-center gap-2.5" data-testid="logo-link" aria-label="FablePress home">
    <svg width="34" height="34" viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <path
        d="M20 9c-3.2-2.6-8-3.4-13-2.4v22.8c5-1 9.8-.2 13 2.4 3.2-2.6 8-3.4 13-2.4V6.6C28 5.6 23.2 6.4 20 9Z"
        fill={dark ? "#FDFBF7" : "#3A5A40"}
      />
      <path d="M20 9v22.8" stroke={dark ? "#2C363F" : "#FDFBF7"} strokeWidth="1.4" />
      <path
        d="M27.5 3.5l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9.9-2.1Z"
        fill="#D97757"
      />
    </svg>
    <span className={`font-display text-xl font-semibold tracking-tight ${dark ? "text-[#FDFBF7]" : "text-[#2C363F]"}`}>
      FablePress
    </span>
  </a>
);

export default Logo;
