/**
 * The config errors of a deploy, as the editor shows them: keyed by the node the editor edits.
 *
 * The runtime keys each error by the deployed node id. A subflow's inner node is deployed as
 * `<instance>~…~<inner>` (nested instances nest the prefix), and the editor edits the inner node
 * itself, so its key is the last segment. The first segment is the instance the error came from.
 * The same error from several instances is listed once, with every instance.
 */
import type { FieldError } from '../catalog.svelte';

/** A string with a `${…}` placeholder: the browser and the validate endpoint skip it, the deploy checks it expanded. */
const hasPlaceholder = (value: unknown) => typeof value === 'string' && value.includes('${');

/**
 * Whether a deploy error outlives a live check of its node. The check cannot see what a deploy checks:
 * a subflow inner node's error (it carries `instances`), an error on a field holding `${…}`, and a
 * model-level error (field "") when any top-level string of the config holds `${…}`.
 */
function keepsDeployError(error: FieldError, config: Record<string, unknown>): boolean {
  if (error.instances?.length) return true;
  if (error.field === '') return Object.values(config).some(hasPlaceholder);
  return hasPlaceholder(config[error.field]);
}

/**
 * The errors one node shows: its live check replaces its deploy errors, except those `keepsDeployError`.
 * Without a live check the deploy errors stand.
 */
export function mergeConfigErrors(
  deployed: FieldError[] = [],
  live: FieldError[] | undefined,
  config: Record<string, unknown>,
): FieldError[] {
  if (live === undefined) return deployed;
  const kept = deployed.filter((e) => keepsDeployError(e, config));
  const fresh = live.filter((l) => !kept.some((k) => k.field === l.field && k.message === l.message));
  return [...kept, ...fresh];
}

/** Whether every node that failed in a deploy failed on its config (it has field errors). */
export function onlyConfigFailures(errors: Record<string, string>, fieldErrors: Record<string, FieldError[]>): boolean {
  return Object.keys(errors).every((id) => id in fieldErrors);
}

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

/** The ids of the nodes whose config differs between two node lists: changed, added or removed. */
export function changedConfigIds(
  before: { id: string; data: { config: unknown } }[],
  after: { id: string; data: { config: unknown } }[],
): string[] {
  const configs = (nodes: typeof before) => new Map(nodes.map((n) => [n.id, JSON.stringify(n.data.config)]));
  const a = configs(before);
  const b = configs(after);
  return [...new Set([...a.keys(), ...b.keys()])].filter((id) => a.get(id) !== b.get(id));
}

/** `errors` without the entries of `ids` (a copy: `errors` is not changed). */
export function withoutEntries(errors: Record<string, FieldError[]>, ids: string[]): Record<string, FieldError[]> {
  const out = { ...errors };
  for (const id of ids) delete out[id];
  return out;
}
