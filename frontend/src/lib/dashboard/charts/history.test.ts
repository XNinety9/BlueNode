import { describe, expect, it } from 'vitest';
import { addPoint, type History } from './history';

describe('addPoint', () => {
  it('adds to the default series', () => {
    expect(addPoint(undefined, { point: { t: 1, v: 2 }, keep: 5 }, 10)).toEqual({ '': [{ t: 1, v: 2 }] });
  });

  it('keeps named series apart, keep per series', () => {
    let h: History | undefined;
    for (const v of [1, 2, 3]) h = addPoint(h, { point: { t: v, v }, keep: 2, s: 'a' }, 10);
    h = addPoint(h, { point: { t: 4, v: 9 }, keep: 2, s: 'b' }, 10);
    expect(h).toEqual({ a: [{ t: 2, v: 2 }, { t: 3, v: 3 }], b: [{ t: 4, v: 9 }] });
  });

  it('replaces the last point', () => {
    const h = addPoint({ '': [{ t: 1, v: 1 }] }, { point: { t: 2, v: 5 }, keep: 5, replace: true }, 10);
    expect(h).toEqual({ '': [{ t: 2, v: 5 }] });
  });

  it('drops points older than the window (seconds)', () => {
    const h = addPoint({ '': [{ t: 1000, v: 1 }, { t: 7000, v: 2 }] }, { point: { t: 12000, v: 3 }, keep: 50, window: 10 }, 12000);
    expect(h[''].map((p) => p.v)).toEqual([2, 3]);
  });

  it('does not change its input', () => {
    const before: History = { '': [{ t: 1, v: 1 }] };
    addPoint(before, { point: { t: 2, v: 2 }, keep: 1 }, 10);
    expect(before).toEqual({ '': [{ t: 1, v: 1 }] });
  });

  it('never drops the newest point to the window', () => {
    const h = addPoint(undefined, { point: { t: 0, v: 1 }, keep: 5, window: 10 }, 60000);
    expect(h[''].map((p) => p.v)).toEqual([1]);
  });
});
