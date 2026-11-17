/**
 * The config errors of a deploy, as the editor shows them: keyed by the node the editor edits.
 *
 * The runtime keys each error by the deployed node id. A subflow's inner node is deployed as
 * `<instance>~…~<inner>` (nested instances nest the prefix), and the editor edits the inner node
 * itself, so its key is the last segment. The first segment is the instance the error came from.
 * The same error from several instances is listed once, with every instance.
 */
import type { FieldError } from '../catalog.svelte';

export function editorConfigErrors(deployed: Record<string, FieldError[]>): Record<string, FieldError[]> {
  const out: Record<string, FieldError[]> = {};
  for (const [deployedId, errors] of Object.entries(deployed)) {
    const parts = deployedId.split('~');
    const node = parts[parts.length - 1];
    const instance = parts.length > 1 ? parts[0] : undefined;
    const list = (out[node] ??= []);
    for (const e of errors) {
      const same = list.find((x) => x.field === e.field && x.message === e.message);
      if (!same) {
        list.push({ field: e.field, message: e.message, ...(instance ? { instances: [instance] } : {}) });
      } else if (instance && !same.instances?.includes(instance)) {
        same.instances = [...(same.instances ?? []), instance];
      }
    }
  }
  return out;
}
