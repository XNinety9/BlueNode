import { afterEach, expect, test, vi } from 'vitest';
import { studio } from './studio.svelte';

afterEach(() => vi.unstubAllGlobals());

test('clicking the widget being edited keeps its unsaved changes', async () => {
  const fetch = vi.fn(async () => new Response(JSON.stringify({ html: '<p>saved</p>' }), { status: 200 }));
  vi.stubGlobal('fetch', fetch);
  await studio.openWidget('plan');
  studio.html = '<p>edited, not saved</p>';
  fetch.mockClear();
  await studio.openWidget('plan');
  expect(studio.html).toBe('<p>edited, not saved</p>');
  expect(fetch).not.toHaveBeenCalled();
});
