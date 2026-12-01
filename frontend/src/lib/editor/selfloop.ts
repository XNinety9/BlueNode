// A wire from a node to itself (a widget's clicks fed back into its node, a retry loop…). The usual bezier
// would run behind the node, leaving two stubs at its ends: this one goes out right, over the node, and back
// in from the left.

const OUT = 40; // how far the loop leaves the ports sideways
const ABOVE = 52; // how far above the highest port it passes (clears a node of one or two outputs)

/** SVG path of a self-loop from the output port (sx, sy) to the input port (tx, ty) of the same node. */
export function selfLoopPath(sx: number, sy: number, tx: number, ty: number): string {
  const top = Math.min(sy, ty) - ABOVE;
  const r = Math.min(OUT, 24);
  return [
    `M ${sx} ${sy}`,
    `C ${sx + OUT} ${sy} ${sx + OUT} ${top + r} ${sx + OUT} ${top + r}`,
    `Q ${sx + OUT} ${top} ${sx + OUT - r} ${top}`,
    `L ${tx - OUT + r} ${top}`,
    `Q ${tx - OUT} ${top} ${tx - OUT} ${top + r}`,
    `C ${tx - OUT} ${ty} ${tx - OUT} ${ty} ${tx} ${ty}`,
  ].join(' ');
}
