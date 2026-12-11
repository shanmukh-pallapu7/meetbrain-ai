export function BrandMark({ size = 20 }: { size?: number }) {
  return (
    <svg
      aria-hidden="true"
      className="brand-symbol"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M7.25 4.75h9.5a3 3 0 0 1 3 3v5.5a3 3 0 0 1-3 3h-4.9l-4.6 3.25v-3.25h-.5a3 3 0 0 1-3-3v-5.5a3 3 0 0 1 3.5-3Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path
        d="M8.25 9.5h7.5M8.25 12.5h4.5"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}
