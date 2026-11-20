import type { Connection } from '@xyflow/svelte';
import { SERVICE_OUT, edgeId, slotOf } from '../types';

/**
 * The wire a connection drawn in the editor becomes. It gets the id the wire has when the flow
 * is loaded, which is also the id the runtime names in its activity events: with Svelte Flow's
 * default id, a freshly drawn wire did not light up until the page was reloaded.
 */
export function wireFor<C extends Connection>(c: C) {
  const slot = slotOf(c.targetHandle);
  if (c.sourceHandle === SERVICE_OUT && slot) return { ...c, id: `${c.source}=>${c.target}.${slot}`, type: 'service' };
  const output = Number(String(c.sourceHandle ?? 'out-0').replace('out-', '')) || 0;
  return { ...c, id: edgeId(c.source, output, c.target), type: 'pulse' };
}
