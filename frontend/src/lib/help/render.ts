// Markdown → sanitized HTML. Lazily imported: marked + DOMPurify only load when help is shown.
import { marked } from 'marked';
import DOMPurify from 'dompurify';

export function render(source: string): string {
  return DOMPurify.sanitize(marked.parse(source ?? '', { async: false, gfm: true }) as string);
}
