import type { NodeType } from '../catalog.svelte';

/**
 * The node types the palette and Ctrl+K offer: the ones whose category is not hidden.
 * Unknown ids in `hidden` match nothing. Nodes already placed in flows are not filtered
 * here: they keep their icon and colour wherever they are drawn.
 */
export function visibleTypes(types: NodeType[], hidden: string[]): NodeType[] {
  if (!hidden.length) return types;
  const off = new Set(hidden);
  return types.filter((t) => !off.has(t.category));
}
