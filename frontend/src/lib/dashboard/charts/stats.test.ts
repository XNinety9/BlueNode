import { describe, expect, it } from 'vitest';
import { bins } from './stats';

describe('bins', () => {
  it('counts values in equal ranges, the last one closed', () => {
    expect(bins([0, 1, 2, 3, 4], 2)).toEqual({ edges: [0, 2, 4], counts: [2, 3] });
  });

  it('puts equal values in one bin', () => {
    expect(bins([5, 5, 5], 4)).toEqual({ edges: [5, 5], counts: [3] });
  });

  it('is empty without values', () => {
    expect(bins([], 10)).toEqual({ edges: [], counts: [] });
  });
});
