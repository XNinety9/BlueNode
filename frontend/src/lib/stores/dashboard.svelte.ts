// Dashboard layout: which widget sits where on each page.
// Each widget belongs to a ui-* node; its page comes from the node's `group`
// config, its position/size is stored in the project's dashboard.yaml.
import { api } from '../api';
import { flows } from './flows.svelte';
import { findType } from '../catalog.svelte';

export interface Placement {
  id: string; // node id
  x: number;
  y: number;
  w: number;
  h: number;
}

export const COLS = 12;

const DEFAULT_SIZE: Record<string, { w: number; h: number }> = {
  button: { w: 3, h: 1 },
  switch: { w: 3, h: 1 },
  slider: { w: 3, h: 2 },
  text: { w: 3, h: 1 },
  gauge: { w: 3, h: 3 },
  chart: { w: 6, h: 3 },
  flow: { w: 6, h: 3 },
};

let saveTimer: ReturnType<typeof setTimeout> | undefined;

class DashboardStore {
  pages = $state<string[]>(['Home']);
  page = $state('Home');
  editing = $state(false);
  layouts = $state<Record<string, Placement[]>>({});

  layout = $derived(this.layouts[this.page] ?? []);

  async load() {
    const data = await api.get<{ pages: string[]; layouts: Record<string, Placement[]> }>('/api/dashboard');
    this.pages = data.pages.length ? data.pages : ['Home'];
    this.layouts = data.layouts;
    if (!this.pages.includes(this.page)) this.page = this.pages[0];
  }

  /** Persist to the project (debounced). */
  private save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      api.put('/api/dashboard', { pages: this.pages, layouts: this.layouts }).catch(() => {});
    }, 400);
  }

  /** Widget kind rendered for a node, if it has one that lives on a grid. */
  widgetOf(type: string): string | null {
    const w = findType(type)?.widget;
    return w && w in DEFAULT_SIZE ? w : null;
  }

  /** ui-* nodes assigned to the current page but not placed yet. */
  get unplaced() {
    const placed = new Set(this.layout.map((p) => p.id));
    return flows.allNodes.filter(
      (n) => this.widgetOf(n.data.type) && n.data.config.group === this.page && !placed.has(n.id),
    );
  }

  collides(p: Placement, ignore: string): boolean {
    return this.layout.some(
      (o) => o.id !== ignore && p.x < o.x + o.w && p.x + p.w > o.x && p.y < o.y + o.h && p.y + p.h > o.y,
    );
  }

  move(id: string, next: Omit<Placement, 'id'>) {
    const p = { id, ...next };
    if (p.x < 0 || p.y < 0 || p.x + p.w > COLS || this.collides(p, id)) return false;
    this.layouts[this.page] = this.layout.map((o) => (o.id === id ? p : o));
    this.save();
    return true;
  }

  place(id: string, type: string) {
    const size = DEFAULT_SIZE[this.widgetOf(type) ?? ''] ?? { w: 3, h: 2 };
    for (let y = 0; y < 100; y++) {
      for (let x = 0; x <= COLS - size.w; x++) {
        const p = { id, x, y, ...size };
        if (!this.collides(p, id)) {
          this.layouts[this.page] = [...this.layout, p];
          this.save();
          return;
        }
      }
    }
  }

  remove(id: string) {
    this.layouts[this.page] = this.layout.filter((p) => p.id !== id);
    this.save();
  }

  addPage(name: string) {
    const n = name.trim();
    if (!n || this.pages.includes(n)) return;
    this.pages = [...this.pages, n];
    this.layouts[n] = [];
    this.page = n;
    this.save();
  }
}

export const dashboard = new DashboardStore();
