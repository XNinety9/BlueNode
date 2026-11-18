// Live state of the runtime, streamed over the WebSocket (/api/ws):
// messages travelling on wires, node statuses, console entries, widget values.
import { SvelteMap } from 'svelte/reactivity';
import { api } from '../api';
import { flows } from './flows.svelte';
import { loadCatalog } from '../catalog.svelte';

export type Msg = Record<string, unknown> & { payload?: unknown; topic?: string; _msgid?: string };

export interface DebugEntry {
  id: number;
  time: Date;
  nodeId: string;
  nodeName: string;
  nodeType: string;
  tabId: string;
  tabLabel: string;
  /** 'output' = emitted by a node; 'debug' = received by a Debug node; 'error' = raised by a node */
  kind: 'output' | 'debug' | 'error';
  output: number;
  topic?: string;
  value: Msg;
  level: 'info' | 'warn' | 'error';
}

export interface Toast {
  id: number;
  text: string;
  level: 'info' | 'success' | 'warning' | 'error';
}

export interface NodeStatus {
  color: 'green' | 'blue' | 'yellow' | 'red' | 'grey';
  text: string;
}

type RawEntry = Omit<DebugEntry, 'time' | 'tabLabel'> & { time: number };
type Event =
  | { t: 'snapshot'; rev: number; statuses: Record<string, NodeStatus>; values: Record<string, unknown>; series: Record<string, { t: number; v: number }[]>; log: RawEntry[] }
  | { t: 'batch'; events: Event[] }
  | { t: 'wire'; edge: string; msg: Msg }
  | { t: 'status'; node: string; status: NodeStatus | null }
  | { t: 'log'; entry: RawEntry }
  | { t: 'value'; node: string; value: unknown }
  | { t: 'point'; node: string; point: { t: number; v: number }; keep: number }
  | { t: 'toast'; text: string; level: Toast['level']; duration?: number }
  | { t: 'deployed'; rev: number }
  | { t: 'dashboard'; data: unknown }
  | { t: 'catalog' };

const MAX_ENTRIES = 500;
let toastSeq = 0;

class Live {
  connected = $state(false);
  /** edgeId -> timestamp of the last message that travelled on it */
  pulses = new SvelteMap<string, number>();
  /** edgeId -> last message (shown on hover) */
  lastMsg = new SvelteMap<string, Msg>(); // reactive: an open peek follows the new messages
  status = new SvelteMap<string, NodeStatus>();
  /** nodeId -> current widget value (shared by every dashboard client) */
  values = new SvelteMap<string, unknown>();
  /** nodeId -> chart history */
  history = new SvelteMap<string, { t: number; v: number }[]>();
  debug = $state<DebugEntry[]>([]);
  toasts = $state<Toast[]>([]);

  private ws: WebSocket | null = null;
  private retry = 500;

  connect() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/api/ws`);
    this.ws = ws;
    ws.onopen = () => {
      this.connected = true;
      this.retry = 500;
    };
    ws.onmessage = (e) => this.handle(JSON.parse(e.data) as Event);
    ws.onclose = () => {
      this.connected = false;
      this.ws = null;
      setTimeout(() => this.connect(), this.retry);
      this.retry = Math.min(this.retry * 2, 8000);
    };
  }

  private handle(ev: Event) {
    switch (ev.t) {
      case 'batch': {
        const entries: DebugEntry[] = [];
        for (const sub of ev.events) {
          if (sub.t === 'log') entries.push(this.entry(sub.entry));
          else this.handle(sub);
        }
        if (entries.length) this.debug = [...this.debug, ...entries].slice(-MAX_ENTRIES);
        break;
      }
      case 'snapshot':
        this.status.clear();
        for (const [k, v] of Object.entries(ev.statuses)) this.status.set(k, v);
        this.values.clear();
        for (const [k, v] of Object.entries(ev.values)) this.values.set(k, v);
        this.history.clear();
        for (const [k, v] of Object.entries(ev.series)) this.history.set(k, v);
        this.debug = ev.log.map((e) => this.entry(e));
        break;
      case 'wire':
        this.pulses.set(ev.edge, performance.now());
        this.lastMsg.set(ev.edge, ev.msg);
        break;
      case 'status':
        if (ev.status) this.status.set(ev.node, ev.status);
        else this.status.delete(ev.node);
        break;
      case 'log':
        this.debug = [...this.debug.slice(-(MAX_ENTRIES - 1)), this.entry(ev.entry)];
        break;
      case 'value':
        this.values.set(ev.node, ev.value);
        break;
      case 'point': {
        const h = [...(this.history.get(ev.node) ?? []), ev.point];
        this.history.set(ev.node, h.slice(-ev.keep));
        break;
      }
      case 'deployed':
        flows.deployedElsewhere(ev.rev);
        break;
      case 'catalog':
        // a node was saved/removed in the Node Studio
        loadCatalog().catch(() => {});
        break;
      case 'toast':
        this.toast(ev.text, ev.level, ev.duration);
        break;
    }
  }

  private entry(e: RawEntry): DebugEntry {
    return { ...e, time: new Date(e.time), tabLabel: flows.tabs.find((t) => t.id === e.tabId)?.label ?? '' };
  }

  // ---------- actions ----------

  /** A dashboard widget was used. The new value comes back through the WebSocket. */
  widgetInput(nodeId: string, value: unknown) {
    // optimistic update so the widget feels instant
    if (typeof value !== 'boolean' || this.values.has(nodeId)) this.values.set(nodeId, value);
    api.post(`/api/widgets/${nodeId}`, { value }).catch((e) => this.toast(`Widget: ${e.message}`, 'error'));
  }

  /** Inject button on the node itself. */
  inject(nodeId: string) {
    api.post(`/api/nodes/${nodeId}/inject`).catch(() => this.toast('Deploy the flow first to inject', 'warning'));
  }

  toast(text: string, level: Toast['level'] = 'info', seconds = 4.2) {
    const t = { id: toastSeq++, text, level };
    this.toasts = [...this.toasts, t];
    setTimeout(() => (this.toasts = this.toasts.filter((x) => x.id !== t.id)), seconds * 1000);
  }

  clearDebug() {
    this.debug = [];
  }
}

export const live = new Live();
