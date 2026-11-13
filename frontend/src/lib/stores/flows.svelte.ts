import { SvelteSet } from 'svelte/reactivity';
import { api } from '../api';
import { nodeTypeMap, defaultConfig, typeOf, type NodeType } from '../catalog.svelte';
import { dashboard } from './dashboard.svelte';
import { edgeId, type ApiTab, type BNEdge, type BNNode } from '../types';

export class FlowTab {
  id: string;
  label = $state('');
  nodes = $state.raw<BNNode[]>([]);
  edges = $state.raw<BNEdge[]>([]);

  constructor(id: string, label: string, nodes: BNNode[], edges: BNEdge[]) {
    this.id = id;
    this.label = label;
    this.nodes = nodes;
    this.edges = edges;
  }
}

/** Dashboard-page fields default to the page currently shown in the dashboard. */
function pageDefaults(t: NodeType): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(t.config.properties)
      .filter(([, p]) => p.format === 'dashboard-page')
      .map(([k]) => [k, dashboard.page]),
  );
}

interface Snapshot {
  nodes: BNNode[];
  edges: BNEdge[];
}
interface History {
  past: Snapshot[];
  future: Snapshot[];
}
const HISTORY_LIMIT = 100;

/** What Ctrl+C puts in the clipboard (also as JSON text, so it can go to another tab or window). */
export interface ClipboardData {
  bluenode: 1;
  nodes: { id: string; type: string; x: number; y: number; config: Record<string, unknown> }[];
  edges: { source: string; output: number; target: string }[];
}

const clean = (nodes: BNNode[]): BNNode[] =>
  nodes.map(({ id, type, position, data, selected }) => ({
    id,
    type,
    position: { ...position },
    data: structuredClone($state.snapshot(data)) as BNNode['data'],
    selected,
  }));

let counter = 0;
// ids become file names on the server: letters, digits, '-' and '_' only
const uid = (prefix: string) =>
  `${prefix.replace(/[^A-Za-z0-9_-]/g, '-').replace(/^[^A-Za-z0-9]+/, '') || 'node'}-${Date.now().toString(36)}${(counter++).toString(36)}`;

function fromApi(t: ApiTab): FlowTab {
  const nodes: BNNode[] = t.nodes.map((n) => ({
    id: n.id,
    type: 'bn',
    position: { x: n.x, y: n.y },
    // fill in fields added to the node type since the flow was saved
    data: { type: n.type, config: { ...defaultConfig(typeOf(n.type)), ...n.config } },
  }));
  const edges: BNEdge[] = t.edges.map((e) => ({
    id: edgeId(e.source, e.output, e.target),
    source: e.source,
    target: e.target,
    sourceHandle: `out-${e.output}`,
    targetHandle: 'in',
    type: 'pulse',
  }));
  return new FlowTab(t.id, t.label, nodes, edges);
}

function toApi(tab: FlowTab): ApiTab {
  return {
    id: tab.id,
    label: tab.label,
    nodes: tab.nodes.map((n) => ({
      id: n.id,
      type: n.data.type,
      x: Math.round(n.position.x),
      y: Math.round(n.position.y),
      config: n.data.config,
    })),
    edges: tab.edges.map((e) => ({
      source: e.source,
      output: Number(String(e.sourceHandle ?? 'out-0').replace('out-', '')) || 0,
      target: e.target,
    })),
  };
}

class FlowStore {
  tabs = $state<FlowTab[]>([]);
  activeId = $state('');
  selectedId = $state<string | null>(null);
  /** Node ids modified since the last deploy (shown with a dot, like Node-RED). */
  changed = new SvelteSet<string>();
  structureDirty = $state(false);
  deploying = $state(false);
  /** per tab undo/redo stacks; bumped to make canUndo/canRedo reactive */
  private history = new Map<string, History>();
  private historyRev = $state(0);
  private lastEdit = { key: '', at: 0 };

  active = $derived(this.tabs.find((t) => t.id === this.activeId) ?? this.tabs[0]);
  selected = $derived(this.active?.nodes.find((n) => n.id === this.selectedId) ?? null);
  dirty = $derived(this.changed.size > 0 || this.structureDirty);

  async load() {
    const data = await api.get<{ tabs: ApiTab[] }>('/api/flows');
    this.tabs = data.tabs.map(fromApi);
    if (!this.tabs.length) this.tabs = [new FlowTab('flow-1', 'Flow 1', [], [])];
    this.activeId = this.tabs[0].id;
    this.changed.clear();
    this.structureDirty = false;
  }

  /** Send every tab to the runtime. Returns the runtime's report. */
  async deploy(): Promise<{ started: number; stopped: number; errors: Record<string, string> }> {
    this.deploying = true;
    try {
      const res = await api.put<{ started: number; stopped: number; errors: Record<string, string> }>(
        '/api/flows',
        { tabs: this.tabs.map(toApi) },
      );
      this.changed.clear();
      this.structureDirty = false;
      return res;
    } finally {
      this.deploying = false;
    }
  }

  /** All nodes across tabs (the runtime sees every tab). */
  get allNodes(): BNNode[] {
    return this.tabs.flatMap((t) => t.nodes);
  }
  get allEdges(): BNEdge[] {
    return this.tabs.flatMap((t) => t.edges);
  }

  findNode(id: string): BNNode | undefined {
    for (const t of this.tabs) {
      const n = t.nodes.find((x) => x.id === id);
      if (n) return n;
    }
  }

  tabOf(nodeId: string): FlowTab | undefined {
    return this.tabs.find((t) => t.nodes.some((n) => n.id === nodeId));
  }

  // ------------------------------------------------------------ history

  private stack(): History {
    let h = this.history.get(this.activeId);
    if (!h) this.history.set(this.activeId, (h = { past: [], future: [] }));
    return h;
  }

  private snapshot(): Snapshot {
    return { nodes: clean(this.active.nodes), edges: this.active.edges.map((e) => ({ ...e })) };
  }

  /** A snapshot to commit later with `commit()` (gestures that may turn out to change nothing). */
  begin(): Snapshot {
    return this.snapshot();
  }

  /** Commit a snapshot taken with `begin()` if the tab changed since. */
  commit(before: Snapshot): boolean {
    const moved = this.active.nodes.some((n) => {
      const b = before.nodes.find((x) => x.id === n.id);
      return !b || b.position.x !== n.position.x || b.position.y !== n.position.y;
    });
    const changed = moved || before.nodes.length !== this.active.nodes.length;
    if (changed) this.checkpoint(before);
    return changed;
  }

  /** Record the current state of the active tab (or `state`) before changing it. */
  checkpoint(state?: Snapshot) {
    const h = this.stack();
    h.past.push(state ?? this.snapshot());
    if (h.past.length > HISTORY_LIMIT) h.past.shift();
    h.future = [];
    this.lastEdit = { key: '', at: 0 };
    this.historyRev++;
  }

  get canUndo() {
    this.historyRev;
    return (this.history.get(this.activeId)?.past.length ?? 0) > 0;
  }
  get canRedo() {
    this.historyRev;
    return (this.history.get(this.activeId)?.future.length ?? 0) > 0;
  }

  private restore(s: Snapshot) {
    this.active.nodes = s.nodes;
    this.active.edges = s.edges;
    if (this.selectedId && !s.nodes.some((n) => n.id === this.selectedId)) this.selectedId = null;
    this.structureDirty = true;
    this.historyRev++;
  }

  undo() {
    const h = this.stack();
    const prev = h.past.pop();
    if (!prev) return;
    h.future.push(this.snapshot());
    this.restore(prev);
  }

  redo() {
    const h = this.stack();
    const next = h.future.pop();
    if (!next) return;
    h.past.push(this.snapshot());
    this.restore(next);
  }

  // ------------------------------------------------------- copy / paste

  copySelection(): ClipboardData | null {
    const nodes = this.active.nodes.filter((n) => n.selected);
    if (!nodes.length) return null;
    const ids = new Set(nodes.map((n) => n.id));
    return {
      bluenode: 1,
      nodes: nodes.map((n) => ({
        id: n.id,
        type: n.data.type,
        x: n.position.x,
        y: n.position.y,
        config: structuredClone($state.snapshot(n.data.config)) as Record<string, unknown>,
      })),
      edges: this.active.edges
        .filter((e) => ids.has(e.source) && ids.has(e.target))
        .map((e) => ({
          source: e.source,
          output: Number(String(e.sourceHandle ?? 'out-0').replace('out-', '')) || 0,
          target: e.target,
        })),
    };
  }

  deleteSelection() {
    const ids = new Set(this.active.nodes.filter((n) => n.selected).map((n) => n.id));
    if (!ids.size) return;
    this.checkpoint();
    this.active.nodes = this.active.nodes.filter((n) => !ids.has(n.id));
    this.active.edges = this.active.edges.filter((e) => !ids.has(e.source) && !ids.has(e.target));
    if (this.selectedId && ids.has(this.selectedId)) this.selectedId = null;
    this.structureDirty = true;
  }

  /** Paste nodes with fresh ids. `at` = flow position of the top-left node (default: offset copy). */
  paste(data: ClipboardData, at?: { x: number; y: number }): number {
    if (!data?.nodes?.length) return 0;
    this.checkpoint();
    const minX = Math.min(...data.nodes.map((n) => n.x));
    const minY = Math.min(...data.nodes.map((n) => n.y));
    const dx = at ? at.x - minX : 40;
    const dy = at ? at.y - minY : 40;
    const ids = new Map(data.nodes.map((n) => [n.id, uid(n.type)]));
    const pasted: BNNode[] = data.nodes.map((n) => ({
      id: ids.get(n.id)!,
      type: 'bn',
      position: { x: n.x + dx, y: n.y + dy },
      data: { type: n.type, config: { ...defaultConfig(typeOf(n.type)), ...n.config } },
      selected: true,
    }));
    // node-list fields pointing at copied nodes follow the copies
    for (const n of pasted) {
      for (const [k, v] of Object.entries(n.data.config)) {
        if (Array.isArray(v) && v.every((x) => typeof x === 'string')) {
          n.data.config[k] = v.map((x) => ids.get(x) ?? x);
        }
      }
    }
    const edges: BNEdge[] = data.edges
      .filter((e) => ids.has(e.source) && ids.has(e.target))
      .map((e) => {
        const source = ids.get(e.source)!;
        const target = ids.get(e.target)!;
        return {
          id: edgeId(source, e.output, target),
          source,
          target,
          sourceHandle: `out-${e.output}`,
          targetHandle: 'in',
          type: 'pulse',
        };
      });
    this.active.nodes = [...this.active.nodes.map((n) => ({ ...n, selected: false })), ...pasted];
    this.active.edges = [...this.active.edges, ...edges];
    for (const n of pasted) this.changed.add(n.id);
    this.selectedId = pasted.length === 1 ? pasted[0].id : null;
    return pasted.length;
  }

  // ---------------------------------------------------------- editing

  addNode(type: string, position: { x: number; y: number }, overrides: Record<string, unknown> = {}): string {
    const t = nodeTypeMap[type];
    const id = uid(type);
    this.checkpoint();
    const node: BNNode = {
      id,
      type: 'bn',
      position,
      data: { type, config: { ...defaultConfig(t), ...pageDefaults(t), ...overrides } },
    };
    this.active.nodes = [...this.active.nodes.map((n) => ({ ...n, selected: false })), { ...node, selected: true }];
    this.selectedId = id;
    this.changed.add(id);
    return id;
  }

  updateConfig(id: string, key: string, value: unknown) {
    // typing in a field = one undo step, not one per keystroke
    const editKey = `${id}/${key}`;
    const now = Date.now();
    if (this.lastEdit.key !== editKey || now - this.lastEdit.at > 1500) this.checkpoint();
    this.lastEdit = { key: editKey, at: now };
    this.active.nodes = this.active.nodes.map((n) =>
      n.id === id ? { ...n, data: { ...n.data, config: { ...n.data.config, [key]: value } } } : n,
    );
    this.changed.add(id);
  }

  addTab() {
    const id = uid('flow');
    this.tabs.push(new FlowTab(id, `Flow ${this.tabs.length + 1}`, [], []));
    this.activeId = id;
    this.structureDirty = true;
  }

  markStructureChanged() {
    this.structureDirty = true;
  }
}

export const flows = new FlowStore();
