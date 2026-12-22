/* The player's own icons: filled and rounded, in the style of a music app's controls.
   Each is drawn on a 24-unit square and takes its colour from the button. */

const Icon = ({ size = 24, children, ...props }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...props}>{children}</svg>
)
const line = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round', strokeLinejoin: 'round' }

export const PlayIcon = (p) => (
  <Icon {...p}><path fill="currentColor" d="M8 5.6v12.8a1.1 1.1 0 0 0 1.7.9l10-6.4a1.1 1.1 0 0 0 0-1.8l-10-6.4A1.1 1.1 0 0 0 8 5.6z" /></Icon>
)
export const PauseIcon = (p) => (
  <Icon {...p}><rect fill="currentColor" x="6" y="5" width="4.2" height="14" rx="1.3" /><rect fill="currentColor" x="13.8" y="5" width="4.2" height="14" rx="1.3" /></Icon>
)
const Skip = (p) => (
  <Icon {...p}>
    <rect fill="currentColor" x="4.5" y="5" width="2.6" height="14" rx="1.1" />
    <path fill="currentColor" d="M19.5 6.1v11.8a1.1 1.1 0 0 1-1.7.9l-9-5.9a1.1 1.1 0 0 1 0-1.8l9-5.9a1.1 1.1 0 0 1 1.7.9z" />
  </Icon>
)
export const PreviousIcon = Skip
export const NextIcon = (p) => <Skip {...p} style={{ scale: '-1 1' }} />
export const ShuffleIcon = (p) => (
  <Icon {...p}><g {...line}>
    <path d="M3 17h2.8c1.8 0 2.9-.8 3.9-2.2l3.6-5.6c1-1.4 2.1-2.2 3.9-2.2H20" />
    <path d="M3 7h2.8c1.8 0 2.9.8 3.9 2.2l.5.8m3.6 4l.5.8c1 1.4 2.1 2.2 3.9 2.2H20" />
    <path d="M17.5 4.5L20 7l-2.5 2.5M17.5 14.5L20 17l-2.5 2.5" />
  </g></Icon>
)
export const RepeatIcon = (p) => (
  <Icon {...p}><g {...line}>
    <path d="M10 18H7.5A3.5 3.5 0 0 1 4 14.5v-5A3.5 3.5 0 0 1 7.5 6h9A3.5 3.5 0 0 1 20 9.5v5a3.5 3.5 0 0 1-3.5 3.5H14" />
    <path d="M16.3 15.6L14 18l2.3 2.4" />
  </g></Icon>
)
