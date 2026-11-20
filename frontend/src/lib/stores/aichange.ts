// Text of the toast shown for a change the AI made to one of its tabs.
export function aiChangeText(ev: { action: 'created' | 'updated' | 'deleted'; label: string }): string {
  return `AI ${ev.action} “${ev.label}”`;
}
