import { expect, test } from 'vitest';
import { selfLoopPath } from './selfloop';

const points = (d: string) => (d.match(/-?\d+(\.\d+)?/g) ?? []).map(Number);

test('a wire from a node to itself goes out right, over the node, and back in left', () => {
  const d = selfLoopPath(300, 100, 100, 100); // output at x=300, input at x=100, same height
  const ys = points(d).filter((_, i) => i % 2 === 1);
  const xs = points(d).filter((_, i) => i % 2 === 0);
  expect(d.startsWith('M 300 100')).toBe(true);
  expect(d.endsWith('100 100')).toBe(true);
  expect(Math.min(...ys)).toBeLessThan(100 - 40); // above the node, not through it
  expect(Math.max(...xs)).toBeGreaterThan(300); // leaves to the right of the output
  expect(Math.min(...xs)).toBeLessThan(100); // comes back from the left of the input
});

test('from a lower output, the loop still clears the higher input', () => {
  const ys = points(selfLoopPath(300, 140, 100, 100)).filter((_, i) => i % 2 === 1);
  expect(Math.min(...ys)).toBeLessThan(100 - 40);
});
