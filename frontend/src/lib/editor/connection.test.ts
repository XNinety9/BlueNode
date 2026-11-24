import { describe, expect, it } from 'vitest';
import { canLinkEnv, dropEnvWiresOf, envHandleShown, wireFor } from './connection';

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

describe('Env wires', () => {
  it('link an Env node of scope wired or flow to any node but Env nodes and shortcuts', () => {
    expect(canLinkEnv('env', 'wired', 'inject', false)).toBe(true);
    expect(canLinkEnv('env', 'flow', 'mqtt-broker', false)).toBe(true);
    expect(canLinkEnv('env', 'flow', 'subflow:sf', false)).toBe(true);
    expect(canLinkEnv('env', 'page', 'inject', false)).toBe(false);
    expect(canLinkEnv('env', 'pages', 'inject', false)).toBe(false);
    expect(canLinkEnv('env', 'wired', 'env', true)).toBe(false);
    expect(canLinkEnv('env', 'wired', 'server-ref', false)).toBe(false);
    expect(canLinkEnv('mqtt', 'wired', 'inject', false)).toBe(false);
    expect(canLinkEnv(null, undefined, 'inject', false)).toBe(false);
  });

  it('show the env diamond while dragging from an Env node, or once linked', () => {
    expect(envHandleShown(false, false)).toBe(false);
    expect(envHandleShown(true, false)).toBe(true);
    expect(envHandleShown(false, true)).toBe(true);
  });

  it('name an env wire after its Env node, so a node can have several', () => {
    const c = { source: 'e1', sourceHandle: 'svc', target: 'n1', targetHandle: 'svc-env' };
    expect(wireFor(c).id).toBe('e1=>n1.env');
    expect(wireFor({ ...c, source: 'e2' }).id).toBe('e2=>n1.env');
  });

  it('drops env wires of an Env node whose scope has no wires', () => {
    const edges = [
      { id: 'e1=>a.env', source: 'e1', target: 'a', sourceHandle: 'svc', targetHandle: 'svc-env', type: 'service' as const },
      { id: 'e2=>a.env', source: 'e2', target: 'a', sourceHandle: 'svc', targetHandle: 'svc-env', type: 'service' as const },
      { id: 'b=>c.broker', source: 'e1', target: 'c', sourceHandle: 'svc', targetHandle: 'svc-broker', type: 'service' as const },
    ];
    expect(dropEnvWiresOf(edges, 'e1').map((e) => e.id)).toEqual(['e2=>a.env', 'b=>c.broker']);
  });
});
