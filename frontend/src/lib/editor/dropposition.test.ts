import { describe, expect, it } from 'vitest';
import { NODE_SIZE, nodeCornerAt } from './dropposition';

describe('nodeCornerAt', () => {
  it('puts the center of a default-sized node on the point', () => {
    const c = nodeCornerAt({ x: 400, y: 300 }, 1);
    expect(c.x + NODE_SIZE.width / 2).toBeCloseTo(400, 0);
    expect(c.y + NODE_SIZE.height / 2).toBeCloseTo(300, 0);
  });

  it('snaps the corner to the grid', () => {
    expect(nodeCornerAt({ x: 403, y: 296 }, 10)).toEqual({ x: 320, y: 270 });
  });

  it('works in flow units: the same flow point gives the same corner at any zoom', () => {
    // the caller converts the screen point to flow units first; zoom no longer matters here
    expect(nodeCornerAt({ x: -15, y: 24 }, 10)).toEqual({ x: -100, y: 0 });
  });
});
