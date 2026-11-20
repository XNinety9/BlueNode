import { describe, expect, it } from 'vitest';
import { selectionTracker } from './selection';

describe('selectionTracker', () => {
  it('reports a selection the first time, and when it changes', () => {
    const changed = selectionTracker();
    expect(changed([{ id: 'a' }])).toBe(true);
    expect(changed([{ id: 'a' }, { id: 'b' }])).toBe(true);
    expect(changed([])).toBe(true);
  });

  it('ignores the same selection reported again (Svelte Flow does it whenever the nodes change)', () => {
    const changed = selectionTracker();
    changed([{ id: 'a' }, { id: 'b' }]);
    expect(changed([{ id: 'a' }, { id: 'b' }])).toBe(false);
    expect(changed([{ id: 'b' }, { id: 'a' }])).toBe(false); // same nodes, another order
  });
});
