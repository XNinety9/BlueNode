/** Width of the editor's right column (Inspector, Console, Help), in px. */
export const SIDE_DEFAULT = 380;
export const SIDE_MIN = 300;
const PALETTE = 232;
const CANVAS_MIN = 360;

/** A width the column can take in a window `viewport` px wide: the palette and some canvas stay visible. */
export function clampSideWidth(width: number, viewport: number): number {
  if (!Number.isFinite(width)) return SIDE_DEFAULT;
  const max = Math.max(SIDE_MIN, viewport - PALETTE - CANVAS_MIN);
  return Math.round(Math.min(Math.max(width, SIDE_MIN), max));
}
