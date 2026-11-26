import { describe, expect, it } from 'vitest';
import { bins, quartiles } from './stats';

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

describe('quartiles', () => {
  it('min, q1, median, q3, max with linear interpolation', () => {
    expect(quartiles([1, 2, 3, 4, 5])).toEqual([1, 2, 3, 4, 5]);
    expect(quartiles([4, 1, 3, 2])).toEqual([1, 1.75, 2.5, 3.25, 4]);
  });

  it('one value, and none', () => {
    expect(quartiles([7])).toEqual([7, 7, 7, 7, 7]);
    expect(quartiles([])).toBeNull();
  });
});
