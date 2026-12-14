/** Nivaya mark: an "N" drawn as one stroke that ends in a saffron dot (the checked venue). Same as /favicon.svg. */
export function LogoMark({ className = "size-7" }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="8" fill="var(--color-ink)" />
      <path
        d="M10 22.5V9.5l12 12.5v-8"
        fill="none"
        stroke="white"
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="22" cy="9.6" r="2.4" fill="var(--color-saffron)" />
    </svg>
  );
}
