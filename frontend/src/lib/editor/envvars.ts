/** The rows of an Env node's variables field, and their checks (what `${NAME}` accepts, unique names). */

export type EnvRow = { name: string; value: string; secret: boolean };

const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

export function envVarProblems(rows: EnvRow[]): (string | null)[] {
  const count = new Map<string, number>();
  for (const r of rows) count.set(r.name, (count.get(r.name) ?? 0) + 1);
  return rows.map((r) => (!NAME.test(r.name) ? 'invalid name' : (count.get(r.name) ?? 0) > 1 ? 'duplicate name' : null));
}

export const addRow = (rows: EnvRow[]): EnvRow[] => [...rows, { name: '', value: '', secret: false }];
export const removeRow = (rows: EnvRow[], i: number): EnvRow[] => rows.filter((_, j) => j !== i);
export const setRow = (rows: EnvRow[], i: number, patch: Partial<EnvRow>): EnvRow[] =>
  rows.map((r, j) => (j === i ? { ...r, ...patch } : r));

/** A config value as rows (missing fields filled in). */
export function asRows(v: unknown): EnvRow[] {
  if (!Array.isArray(v)) return [];
  return v.map((r) => ({
    name: String(r?.name ?? ''),
    value: String(r?.value ?? ''),
    secret: Boolean(r?.secret),
  }));
}
