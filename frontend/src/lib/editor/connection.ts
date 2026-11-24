import type { Connection } from '@xyflow/svelte';
import { SERVICE_OUT, edgeId, serviceIn, slotOf } from '../types';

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

/** The service slot of the wires from an Env node: any node can take several. */
export const ENV_SLOT = 'env';
const ENV_HANDLE = serviceIn(ENV_SLOT);

/** An Env node (or a shortcut to one) of scope wired / flow may be linked to any node but Env nodes and shortcuts. */
export function canLinkEnv(
  sourceProvides: string | null,
  sourceScope: unknown,
  targetType: string,
  targetIsEnv: boolean,
): boolean {
  if (sourceProvides !== ENV_SLOT) return false;
  if (sourceScope !== 'wired' && sourceScope !== 'flow') return false;
  return !targetIsEnv && targetType !== 'env' && targetType !== 'server-ref';
}

/** The env diamond on a node: while a wire is dragged from an Env node, and on nodes already linked. */
export const envHandleShown = (dragging: boolean, hasEnvEdge: boolean) => dragging || hasEnvEdge;

/** The edges without the env wires leaving `envId` (its scope became one without wires). */
export function dropEnvWiresOf<E extends { source: string; targetHandle?: string | null }>(edges: E[], envId: string): E[] {
  return edges.filter((e) => !(e.source === envId && e.targetHandle === ENV_HANDLE));
}
