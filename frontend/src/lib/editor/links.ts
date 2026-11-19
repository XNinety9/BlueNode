// Link lines of the editor: which link nodes reach which, as the runtime connects them (backend nodes/link.py).
// Pure: the store-facing code builds the groups (linkstate.svelte.ts).

export interface LinkNode {
  id: string;
  data: { type: string; config: Record<string, unknown> };
}
/** shared: a flow tab (one channel namespace for all of them); false: a subflow definition (its own namespace) */
export interface LinkGroup {
  id: string;
  label: string;
  shared: boolean;
  nodes: LinkNode[];
}
export interface LinkLine {
  id: string;
  from: string;
  to: string;
}
export interface LinkMap {
  /** per group id: senders → link ins of the same group */
  lines: Record<string, LinkLine[]>;
  /** per sender id: the other flow tabs holding a matching link in (only senders with some are listed) */
  remote: Record<string, { id: string; label: string }[]>;
  /** senders with a channel and no link in anywhere in their namespace */
  orphans: Set<string>;
}

const channelOf = (n: LinkNode): string => String(n.data.config.channel ?? '').trim();
const isLinkIn = (n: LinkNode) => n.data.type === 'link-in';
/** a link out in send mode (a missing mode is send), or a link call */
const isSender = (n: LinkNode) =>
  (n.data.type === 'link-out' && n.data.config.mode !== 'return') || n.data.type === 'link-call';
const hasLinkIn = (g: LinkGroup, channel: string) => g.nodes.some((n) => isLinkIn(n) && channelOf(n) === channel);

export function linkMap(groups: LinkGroup[]): LinkMap {
  const lines: Record<string, LinkLine[]> = {};
  const remote: Record<string, { id: string; label: string }[]> = {};
  const orphans = new Set<string>();
  const shared = groups.filter((g) => g.shared);

  for (const g of groups) {
    lines[g.id] = [];
    const targets = g.nodes.filter(isLinkIn);
    for (const s of g.nodes.filter(isSender)) {
      const channel = channelOf(s);
      if (!channel) continue;
      for (const t of targets) {
        if (channelOf(t) === channel) lines[g.id].push({ id: `link:${s.id}->${t.id}`, from: s.id, to: t.id });
      }
      if (g.shared) {
        if (!shared.some((h) => hasLinkIn(h, channel))) orphans.add(s.id);
        const others = shared.filter((h) => h.id !== g.id && hasLinkIn(h, channel));
        if (others.length) remote[s.id] = others.map((h) => ({ id: h.id, label: h.label }));
      } else if (!hasLinkIn(g, channel)) {
        orphans.add(s.id);
      }
    }
  }
  return { lines, remote, orphans };
}

/** Every channel named by a link node across the groups: trimmed, non-empty, sorted, unique. */
export function channelNames(groups: LinkGroup[]): string[] {
  const names = new Set<string>();
  for (const g of groups) {
    for (const n of g.nodes) {
      if (!['link-in', 'link-out', 'link-call'].includes(n.data.type)) continue;
      const channel = channelOf(n);
      if (channel) names.add(channel);
    }
  }
  return [...names].sort();
}
