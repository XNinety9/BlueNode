/**
 * Svelte Flow calls `onselectionchange` whenever the nodes change while some are selected (its
 * selected nodes are derived from them), not only when the selection does. This tells the real changes
 * apart: it returns true only when the set of selected node ids differs from the last one it saw.
 */
export function selectionTracker(): (nodes: { id: string }[]) => boolean {
  let last: string | null = null;
  return (nodes) => {
    const key = nodes
      .map((n) => n.id)
      .sort()
      .join('\n');
    if (key === last) return false;
    last = key;
    return true;
  };
}
