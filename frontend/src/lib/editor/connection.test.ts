import { describe, expect, it } from 'vitest';
import { wireFor } from './connection';

describe('wireFor', () => {
  it('gives a drawn wire the id the runtime uses for its activity', () => {
    const c = { source: 'inject-1', sourceHandle: 'out-0', target: 'ping-2', targetHandle: 'in' };
    expect(wireFor(c)).toEqual({ ...c, id: 'inject-1:0->ping-2', type: 'pulse' });
  });

  it('keeps the output number of a second output', () => {
    const c = { source: 'ping-2', sourceHandle: 'out-1', target: 'light-3', targetHandle: 'in' };
    expect(wireFor(c).id).toBe('ping-2:1->light-3');
  });

  it('names a service wire after its slot', () => {
    const c = { source: 'broker', sourceHandle: 'svc', target: 'mqtt-in', targetHandle: 'svc-broker' };
    expect(wireFor(c)).toEqual({ ...c, id: 'broker=>mqtt-in.broker', type: 'service' });
  });
});
