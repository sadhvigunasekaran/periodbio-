export function BrandMark({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <circle cx="50" cy="50" r="46" stroke="rgba(217, 98, 128, 0.22)" strokeWidth="1.2" />
      <circle cx="50" cy="50" r="33" stroke="rgba(178, 132, 214, 0.25)" strokeWidth="1.2" />
      <path
        d="M52 20 C36 20 26 32 26 50 C26 68 36 80 52 80 C43 74 39 63 39 50 C39 37 43 26 52 20Z"
        fill="rgba(217, 98, 128, 0.42)"
      />
      <circle cx="54" cy="50" r="14" fill="rgba(217, 98, 128, 0.65)" />
    </svg>
  );
}
