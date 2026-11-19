import { describe, expect, it } from 'vitest';
import { SIDE_DEFAULT, SIDE_MIN, clampSideWidth } from './sidewidth';

describe('clampSideWidth', () => {
  it('keeps a width that fits', () => {
    expect(clampSideWidth(500, 1600)).toBe(500);
  });

  it('never goes below the minimum', () => {
    expect(clampSideWidth(100, 1600)).toBe(SIDE_MIN);
  });

  it('leaves room for the palette and the canvas', () => {
    // 1400 wide: 232 for the palette, 360 kept for the canvas
    expect(clampSideWidth(2000, 1400)).toBe(1400 - 232 - 360);
  });

  it('keeps the minimum on a small window, whatever the room', () => {
    expect(clampSideWidth(800, 700)).toBe(SIDE_MIN);
  });

  it('rounds and falls back to the default on junk', () => {
    expect(clampSideWidth(420.6, 1600)).toBe(421);
    expect(clampSideWidth(Number.NaN, 1600)).toBe(SIDE_DEFAULT);
  });
});
