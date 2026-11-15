/** StoryGrid mark: a 2×2 grid, one accent cell, one open cell. Replace with the company logo when available. */
export function GridMark({ size = 28 }: { size?: number }) {
  return (
    <svg viewBox="0 0 28 28" width={size} height={size} aria-hidden="true">
      <rect x="0" y="0" width="12" height="12" fill="#FF4A1C" />
      <rect x="16" y="0" width="12" height="12" fill="#0A0A0A" />
      <rect x="0" y="16" width="12" height="12" fill="#0A0A0A" />
      <rect x="17" y="17" width="10" height="10" fill="none" stroke="#0A0A0A" strokeWidth="2" />
    </svg>
  );
}

export default function Logo() {
  return (
    <div className="flex items-center gap-3">
      <GridMark />
      <span className="font-display text-[22px] leading-none">
        <span className="font-normal">Story</span>Grid
      </span>
    </div>
  );
}
