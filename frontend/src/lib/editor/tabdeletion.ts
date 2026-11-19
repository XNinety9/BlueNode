/** The part of a flow tab that deleting it depends on (a FlowTab fits). */
interface TabLike {
  id: string;
  nodes: { id: string; data: { type: string; config: Record<string, unknown> } }[];
}

export interface TabDeletion {
  /** a project keeps at least one flow tab */
  allowed: boolean;
  /** nodes deleted with the tab */
  nodes: number;
  /** shortcuts in other tabs that point to a server of this tab: they stop working */
  brokenShortcuts: number;
  /** names (or ids) of this tab's servers those shortcuts use */
  servers: string[];
}

/** What deleting `tab` would do, for the confirmation shown before it. */
export function tabDeletion(tab: TabLike, tabs: TabLike[]): TabDeletion {
  const own = new Map(tab.nodes.map((n) => [n.id, n]));
  const used = new Set<string>();
  let brokenShortcuts = 0;
  for (const other of tabs) {
    if (other.id === tab.id) continue;
    for (const n of other.nodes) {
      const server = n.data.type === 'server-ref' ? String(n.data.config.server ?? '') : '';
      if (server && own.has(server)) {
        brokenShortcuts++;
        used.add(server);
      }
    }
  }
  const servers = [...used].map((id) => String(own.get(id)?.data.config.name || id));
  return { allowed: tabs.length > 1, nodes: tab.nodes.length, brokenShortcuts, servers };
}
