import { SvelteSet } from 'svelte/reactivity';
import { api } from '../api';
import { nodeTypeMap, defaultConfig, typeOf, type NodeType } from '../catalog';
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

let counter = 0;
const uid = (prefix: string) => `${prefix}-${Date.now().toString(36)}${(counter++).toString(36)}`;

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

  addNode(type: string, position: { x: number; y: number }, overrides: Record<string, unknown> = {}): string {
    const t = nodeTypeMap[type];
    const id = uid(type);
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
