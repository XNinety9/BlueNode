import { describe, expect, it } from 'vitest';
import { tabDeletion } from './tabdeletion';

type N = { id: string; data: { type: string; config: Record<string, unknown> } };
const node = (id: string, type: string, config: Record<string, unknown> = {}): N => ({ id, data: { type, config } });
const tab = (id: string, nodes: N[]) => ({ id, nodes });

describe('tabDeletion', () => {
  const living = tab('living', [node('broker', 'mqtt-broker', { name: 'Home broker' }), node('t-in', 'mqtt-in'), node('dbg', 'debug')]);
  const garden = tab('garden', [node('sc1', 'server-ref', { server: 'broker', name: 'Home broker' }), node('g-out', 'mqtt-out')]);
  const alerts = tab('alerts', [node('sc2', 'server-ref', { server: 'broker' }), node('sc3', 'server-ref', { server: 'other' })]);

  it('counts the nodes that go with the tab', () => {
    expect(tabDeletion(living, [living, garden, alerts]).nodes).toBe(3);
  });

  it('counts shortcuts of OTHER tabs pointing to a server of this tab', () => {
    const d = tabDeletion(living, [living, garden, alerts]);
    expect(d.brokenShortcuts).toBe(2);
    expect(d.servers).toEqual(['Home broker']);
  });

  it('ignores shortcuts to servers elsewhere, and shortcuts inside the tab itself', () => {
    const self = tab('self', [node('b2', 'mqtt-broker', { name: '' }), node('sc4', 'server-ref', { server: 'b2' })]);
    expect(tabDeletion(self, [self, alerts]).brokenShortcuts).toBe(0);
    expect(tabDeletion(garden, [living, garden, alerts]).brokenShortcuts).toBe(0);
  });

  it('names an unnamed server by its id', () => {
    const t = tab('t', [node('b3', 'mqtt-broker')]);
    const other = tab('o', [node('sc5', 'server-ref', { server: 'b3' })]);
    expect(tabDeletion(t, [t, other]).servers).toEqual(['b3']);
  });

  it('refuses to delete the last tab', () => {
    expect(tabDeletion(living, [living]).allowed).toBe(false);
    expect(tabDeletion(living, [living, garden]).allowed).toBe(true);
  });
});
