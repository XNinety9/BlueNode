import { describe, expect, it } from 'vitest';
import { lightColor } from './lightColor';

describe('lightColor', () => {
  it.each([
    ['#22c55e', '#22c55e'],
    ['#FFF', '#FFF'],
    ['#abc', '#abc'],
    ['orange', 'orange'],
    ['Orange', 'Orange'],
  ])('accepts %j', (input, expected) => {
    expect(lightColor(input)).toBe(expected);
  });

  it.each([
    ['url(https://example.com/x.png)'],
    ['var(--x)'],
    ['#ggg'],
    ['#22c55e80'],
    ['red;background:url(x)'],
    ['rgb(1, 2, 3)'],
    [''],
    [null],
    [undefined],
    [42],
  ])('rejects %j as off (null)', (input) => {
    expect(lightColor(input)).toBeNull();
  });
});
