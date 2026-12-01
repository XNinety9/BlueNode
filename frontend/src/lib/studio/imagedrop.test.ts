import { expect, test } from 'vitest';
import { imageToSnippet } from './imagedrop';

test('svg dropped as markup, png as data url', async () => {
  const svg = new File(['<svg id="p"/>'], 'plan.svg', { type: 'image/svg+xml' });
  expect(await imageToSnippet(svg)).toBe('<svg id="p"/>');
  const png = new File([new Uint8Array([137, 80, 78, 71])], 'a.png', { type: 'image/png' });
  expect(await imageToSnippet(png)).toBe('<img src="data:image/png;base64,iVBORw==" alt="a.png">');
  await expect(imageToSnippet(new File(['x'], 'a.txt', { type: 'text/plain' }))).rejects.toThrow();
});

test('an svg with an xml prolog keeps only the svg', async () => {
  const svg = new File(['<?xml version="1.0"?>\n<!DOCTYPE svg>\n<svg/>'], 'p.svg', { type: 'image/svg+xml' });
  expect(await imageToSnippet(svg)).toBe('<svg/>');
});

test('names are escaped in alt', async () => {
  const png = new File([new Uint8Array([1])], 'a"b<.png', { type: 'image/png' });
  expect(await imageToSnippet(png)).toContain('alt="a&quot;b&lt;.png"');
});
