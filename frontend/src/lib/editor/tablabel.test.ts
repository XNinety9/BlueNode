import { describe, expect, it } from 'vitest';
import { cleanTabLabel } from './tablabel';

describe('cleanTabLabel', () => {
  it('keeps a new name, trimmed', () => {
    expect(cleanTabLabel('  Garage  ', 'Flow 4')).toBe('Garage');
  });

  it('keeps unicode as typed', () => {
    expect(cleanTabLabel('Défauts réseau', 'Flow 4')).toBe('Défauts réseau');
  });

  it('refuses an empty or blank name', () => {
    expect(cleanTabLabel('', 'Flow 4')).toBeNull();
    expect(cleanTabLabel('   ', 'Flow 4')).toBeNull();
  });

  it('reports no change when the name is the same', () => {
    expect(cleanTabLabel('Flow 4', 'Flow 4')).toBeNull();
    expect(cleanTabLabel(' Flow 4 ', 'Flow 4')).toBeNull();
  });

  it('turns line breaks and tabs into single spaces', () => {
    expect(cleanTabLabel('Living\n\troom', 'Flow 1')).toBe('Living room');
  });
});
