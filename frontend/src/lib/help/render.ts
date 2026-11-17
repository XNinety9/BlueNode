// Markdown → sanitized HTML. Lazily imported: marked + DOMPurify only load when help is shown.
import { marked } from 'marked';
import DOMPurify from 'dompurify';

// Help comes from node docstrings and subflow descriptions — possibly imported or shared: no styling
// of the whole app, no fake forms.
const FORBID_TAGS = ['style', 'form', 'input', 'button', 'textarea', 'select', 'option', 'iframe', 'object', 'embed'];
const FORBID_ATTR = ['style'];

export function render(source: string): string {
  return DOMPurify.sanitize(marked.parse(source ?? '', { async: false, gfm: true }) as string, {
    FORBID_TAGS,
    FORBID_ATTR,
  });
}
