/** A shop awning. Decorative, because the name is always written beside it. */
export function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
        <defs>
          <linearGradient id="logo-glow" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#3f6dff" />
            <stop offset="0.55" stopColor="#ff5fb8" />
            <stop offset="1" stopColor="#ff7a1f" />
          </linearGradient>
        </defs>
        <path
          fill="url(#logo-glow)"
          d="M5 2h14l3 7a3.4 3.4 0 0 1-6.6 1.1 3.5 3.5 0 0 1-6.8 0A3.4 3.4 0 0 1 2 9l3-7Zm-1 12.2c1.700.3 3.300-.1 4.600-1a6 6 0 0 0 6.800 0c1.300.9 2.900 1.300 4.600 1V20a2 2 0 0 1-2 2h-3.500v-4.500a2.500 2.500 0 0 0-5 0V22H6a2 2 0 0 1-2-2v-5.800Z"
        />
      </svg>
      Store Builder
    </span>
  );
}
