/**
 * The name a flow tab gets when the user renames it: trimmed, whitespace runs (line breaks,
 * tabs) collapsed to one space. `null` when there is nothing to change: blank, or the same name.
 */
export function cleanTabLabel(raw: string, current: string): string | null {
  const label = raw.replace(/\s+/g, ' ').trim();
  if (!label || label === current) return null;
  return label;
}
