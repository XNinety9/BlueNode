import { describe, expect, it } from 'vitest';
import { shownBy } from './showif';

describe('shownBy', () => {
  it('without a condition, always', () => {
    expect(shownBy(undefined, {})).toBe(true);
  });

  it('every field of a condition must match; a list is any of its values', () => {
    const cond = { kind: ['line', 'area'], aggregate: 'avg' };
    expect(shownBy(cond, { kind: 'area', aggregate: 'avg' })).toBe(true);
    expect(shownBy(cond, { kind: 'pie', aggregate: 'avg' })).toBe(false);
    expect(shownBy(cond, { kind: 'area', aggregate: 'none' })).toBe(false);
  });

  it('a list of conditions: any of them', () => {
    const conds = [{ kind: ['line'], aggregate: ['avg'] }, { kind: 'candlestick' }];
    expect(shownBy(conds, { kind: 'candlestick', aggregate: 'none' })).toBe(true);
    expect(shownBy(conds, { kind: 'line', aggregate: 'avg' })).toBe(true);
    expect(shownBy(conds, { kind: 'line', aggregate: 'none' })).toBe(false);
  });
});
