/** Config fields that hold code or something like it, shown in a compact code editor. */
export const CODE_FORMATS = ['value', 'template', 'shell'] as const;
export type CodeFormat = (typeof CODE_FORMATS)[number] | 'code' | 'html';

/**
 * The Monaco language of a field. A `value` (Inject payload, Change "to"…) is JSON or plain text: it is
 * coloured as JSON only when it parses, so text such as `timestamp` or `hello` is not marked as wrong.
 * JSON is coloured with the JavaScript tokenizer: no worker, no error squiggles.
 */
export function languageFor(format: CodeFormat, text: string): string {
  if (format === 'template') return 'handlebars';
  if (format === 'shell') return 'shell';
  if (format === 'code') return 'python';
  if (format === 'html') return 'html';
  if (!text.trim()) return 'plaintext';
  try {
    JSON.parse(text);
    return 'javascript';
  } catch {
    return 'plaintext';
  }
}
