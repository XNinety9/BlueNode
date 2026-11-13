import type { BNEdge, BNNode } from '../types';

const COL = 270;
const ROW = 84;

/** Simple layered layout: column = longest path from a source, rows packed in order. */
export function autoLayout(nodes: BNNode[], edges: BNEdge[]): BNNode[] {
  const wired = nodes.filter((n) => n.data.type !== 'comment');
  const depth = new Map<string, number>(wired.map((n) => [n.id, 0]));
  // relax edges (graph is a DAG in practice; cap iterations for safety)
  for (let i = 0; i < wired.length; i++) {
    let changed = false;
    for (const e of edges) {
      const d = (depth.get(e.source) ?? 0) + 1;
      if (depth.has(e.target) && d > (depth.get(e.target) ?? 0)) {
        depth.set(e.target, d);
        changed = true;
      }
    }
    if (!changed) break;
  }
  const rows = new Map<number, number>();
  // keep current vertical order inside each column
  const sorted = [...wired].sort((a, b) => a.position.y - b.position.y);
  const pos = new Map<string, { x: number; y: number }>();
  for (const n of sorted) {
    const d = depth.get(n.id) ?? 0;
    const r = rows.get(d) ?? 0;
    rows.set(d, r + 1);
    pos.set(n.id, { x: d * COL, y: r * ROW });
  }
  return nodes.map((n) => (pos.has(n.id) ? { ...n, position: pos.get(n.id)! } : n));
}
