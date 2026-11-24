import { describe, expect, it } from 'vitest';
import { inlineMd } from './inlinemd';

describe('inlineMd', () => {
  it('turns `code` and **bold** into tags', () => {
    expect(inlineMd('Use `${NAME}` in **any** setting')).toBe('Use <code>${NAME}</code> in <b>any</b> setting');
  });
  it('escapes HTML first, so text cannot inject tags', () => {
    expect(inlineMd('<img src=x onerror=alert(1)> `<b>`')).toBe('&lt;img src=x onerror=alert(1)&gt; <code>&lt;b&gt;</code>');
  });
  it('leaves a lone backtick alone', () => {
    expect(inlineMd('a ` b')).toBe('a ` b');
  });
});
