import { describe, expect, it } from 'vitest';
import { channelNames, linkMap, type LinkGroup } from './links';

type N = { id: string; data: { type: string; config: Record<string, unknown> } };
const node = (id: string, type: string, config: Record<string, unknown> = {}): N => ({ id, data: { type, config } });
const tab = (id: string, label: string, nodes: N[]): LinkGroup => ({ id, label, shared: true, nodes });
const sub = (id: string, label: string, nodes: N[]): LinkGroup => ({ id, label, shared: false, nodes });

describe('linkMap', () => {
  it('joins a link out to the link ins of its channel on the same tab', () => {
    const m = linkMap([
      tab('t1', 'One', [node('o', 'link-out', { channel: 'alerts', mode: 'send' }), node('i', 'link-in', { channel: 'alerts' })]),
    ]);
    expect(m.lines.t1).toEqual([{ id: 'link:o->i', from: 'o', to: 'i' }]);
    expect(m.remote.o).toBeUndefined();
    expect(m.orphans.has('o')).toBe(false);
  });

  it('lists the other tabs of a channel', () => {
    const m = linkMap([
      tab('t1', 'One', [node('o', 'link-out', { channel: 'alerts' })]),
      tab('t2', 'Two', [node('i', 'link-in', { channel: 'alerts' })]),
    ]);
    expect(m.remote.o).toEqual([{ id: 't2', label: 'Two' }]);
    expect(m.lines.t1).toEqual([]);
    expect(m.lines.t2).toEqual([]);
    expect(m.orphans.has('o')).toBe(false);
  });

  it('keeps subflows to themselves', () => {
    const m = linkMap([
      tab('t1', 'One', [node('o', 'link-out', { channel: 'x' })]),
      sub('s1', 'Sub', [node('i', 'link-in', { channel: 'x' })]),
      sub('s2', 'Other', [node('j', 'link-out', { channel: 'y' }), node('k', 'link-in', { channel: 'y' })]),
      sub('s3', 'Third', [node('p', 'link-out', { channel: 'y' })]),
    ]);
    expect(m.lines.s1).toEqual([]);
    expect(m.lines.s2).toEqual([{ id: 'link:j->k', from: 'j', to: 'k' }]);
    expect(m.lines.s3).toEqual([]);
    expect(m.orphans.has('o')).toBe(true);
    expect(m.remote.o).toBeUndefined();
    expect(m.orphans.has('p')).toBe(true);
  });

  it('ignores return-mode link outs and empty channels', () => {
    const m = linkMap([
      tab('t1', 'One', [
        node('r', 'link-out', { mode: 'return', channel: 'alerts' }),
        node('e', 'link-out', { mode: 'send', channel: '' }),
        node('ei', 'link-in', { channel: '' }),
      ]),
    ]);
    expect(m.lines.t1).toEqual([]);
    expect(m.orphans.has('r')).toBe(false);
    expect(m.orphans.has('e')).toBe(false);
    expect(m.remote.e).toBeUndefined();
  });

  it('joins link calls too', () => {
    const m = linkMap([tab('t1', 'One', [node('c', 'link-call', { channel: 'svc' }), node('i', 'link-in', { channel: 'svc' })])]);
    expect(m.lines.t1).toEqual([{ id: 'link:c->i', from: 'c', to: 'i' }]);
  });

  it('trims channels', () => {
    const m = linkMap([tab('t1', 'One', [node('o', 'link-out', { channel: ' a ' }), node('i', 'link-in', { channel: 'a' })])]);
    expect(m.lines.t1).toEqual([{ id: 'link:o->i', from: 'o', to: 'i' }]);
  });

  it('an orphan has no link in anywhere', () => {
    const none = linkMap([tab('t1', 'One', [node('o', 'link-out', { channel: 'nowhere' })]), tab('t2', 'Two', [node('i', 'link-in', { channel: 'other' })])]);
    expect(none.orphans.has('o')).toBe(true);
    const calls = linkMap([tab('t1', 'One', [node('c', 'link-call', { channel: 'nowhere' })])]);
    expect(calls.orphans.has('c')).toBe(true);
    const found = linkMap([tab('t1', 'One', [node('o', 'link-out', { channel: 'x' })]), tab('t2', 'Two', [node('i', 'link-in', { channel: 'x' })])]);
    expect(found.orphans.has('o')).toBe(false);
  });
});

describe('channelNames', () => {
  it('lists the trimmed, non-empty channels of the link nodes, sorted and unique', () => {
    const names = channelNames([
      tab('t1', 'One', [node('o', 'link-out', { channel: ' b ' }), node('c', 'link-call', { channel: 'a' }), node('x', 'link-in', { channel: '' })]),
      sub('s1', 'Sub', [node('i', 'link-in', { channel: 'b' }), node('d', 'debug', { channel: 'z' })]),
    ]);
    expect(names).toEqual(['a', 'b']);
  });
});
