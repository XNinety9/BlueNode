// When a config field is shown: its schema's x-show-if, a condition or a list of conditions (any of them).
// In a condition every field must match; a list of values means any of them.

export type ShowIf = Record<string, unknown> | Record<string, unknown>[];

export function shownBy(cond: ShowIf | undefined, values: Record<string, unknown>): boolean {
  if (!cond) return true;
  const one = (c: Record<string, unknown>) =>
    Object.entries(c).every(([k, want]) => (Array.isArray(want) ? want.includes(values[k]) : values[k] === want));
  return Array.isArray(cond) ? cond.some(one) : one(cond);
}
