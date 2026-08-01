/**
 * The FolderGate mark: a magnifier whose handle is a portcullis.
 *
 * One glyph carrying both halves of the product -- forensics (the lens: we look at what
 * you were about to open) and a gate (the barred handle: nothing passes unexamined).
 *
 * Drawn rather than imported as a raster so it stays crisp at favicon size, inherits
 * `currentColor` for the lens, and needs no network request. The handle keeps its own
 * taupe so the two halves of the idea stay legible even at 20px.
 */
export default function Logo({
  size = 24,
  className = '',
  handle = '#C9C4B5',
}: {
  size?: number
  className?: string
  handle?: string
}) {
  return (
    <svg
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className={className}
      role="img"
      aria-label="FolderGate"
      fill="none"
    >
      {/* Handle first, so the lens ring overlaps it cleanly at the join. */}
      <g transform="rotate(45 35.5 35.5)">
        <rect x="35.5" y="31.2" width="23" height="8.6" rx="1.4" fill={handle} />
        {/* The portcullis bars. Three reads as a gate; more reads as noise at 20px. */}
        <rect x="42.4" y="31.2" width="1.9" height="8.6" fill="currentColor" opacity="0.85" />
        <rect x="47.6" y="31.2" width="1.9" height="8.6" fill="currentColor" opacity="0.85" />
        <rect x="52.8" y="31.2" width="1.9" height="8.6" fill="currentColor" opacity="0.85" />
      </g>
      <circle cx="25" cy="25" r="14.4" stroke="currentColor" strokeWidth="5.2" />
    </svg>
  )
}
