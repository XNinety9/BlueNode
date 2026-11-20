import { describe, expect, it } from 'vitest';
import type { NodeType } from '../catalog.svelte';
import { visibleTypes } from './palettefilter';

// Only the fields the filter reads: type and category.
const node = (type: string, category: string) => ({ type, category, label: type }) as unknown as NodeType;

const types = [node('inject', 'common'), node('debug', 'common'), node('function', 'function'), node('mqtt-in', 'network')];

describe('visibleTypes', () => {
  it('removes the nodes of hidden categories', () => {
    expect(visibleTypes(types, ['common']).map((t) => t.type)).toEqual(['function', 'mqtt-in']);
    expect(visibleTypes(types, ['common', 'network']).map((t) => t.type)).toEqual(['function']);
  });

  it('keeps every node when nothing is hidden', () => {
    expect(visibleTypes(types, [])).toEqual(types);
  });

  it('ignores hidden ids that are no category', () => {
    expect(visibleTypes(types, ['no-such-category'])).toEqual(types);
    expect(visibleTypes(types, ['no-such-category', 'function']).map((t) => t.type)).toEqual(['inject', 'debug', 'mqtt-in']);
  });

  it('does not modify the list it was given', () => {
    const copy = [...types];
    visibleTypes(types, ['common']);
    expect(types).toEqual(copy);
  });
});
