/** The inline Markdown of a node's one-line description (`code`, **bold**) as safe HTML. */
const ESC: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function inlineMd(text: string): string {
  return text
    .replace(/[&<>"']/g, (c) => ESC[c])
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
}
