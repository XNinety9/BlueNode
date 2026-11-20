import { describe, expect, it } from 'vitest';
import { CODE_FORMATS, languageFor } from './codefield';

describe('languageFor', () => {
  it('colours a value as JSON only when it is JSON', () => {
    expect(languageFor('value', '{"a": [1, 2]}')).toBe('javascript');
    expect(languageFor('value', '42')).toBe('javascript');
    expect(languageFor('value', ' true ')).toBe('javascript');
    expect(languageFor('value', '"text"')).toBe('javascript');
    expect(languageFor('value', 'timestamp')).toBe('plaintext');
    expect(languageFor('value', 'hello world')).toBe('plaintext');
    expect(languageFor('value', '{"a": ')).toBe('plaintext');
    expect(languageFor('value', '')).toBe('plaintext');
  });

  it('gives templates, commands and code their language', () => {
    expect(languageFor('template', 'Temp {{ payload }}')).toBe('handlebars');
    expect(languageFor('shell', 'ls -la')).toBe('shell');
    expect(languageFor('code', 'x = 1')).toBe('python');
  });

  it('lists the compact formats', () => {
    expect(CODE_FORMATS).toEqual(['value', 'template', 'shell']);
  });
});
