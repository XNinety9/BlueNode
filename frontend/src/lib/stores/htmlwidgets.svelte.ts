// HTML widget files (widgets/<name>.html), fetched once and kept until the server says one changed.
import { SvelteMap } from 'svelte/reactivity';
import { ApiError, api } from '../api';

export interface WidgetInfo {
  name: string;
  size: number;
  owner: string;
  pack: string | null;
}

class HtmlWidgets {
  /** name -> content, or null when there is no such widget */
  private files = new SvelteMap<string, string | null>();
  private loading = new Map<string, Promise<void>>();
  /** every widget of the project and its packs (for the Custom widget node's select, the Studio) */
  list = $state<WidgetInfo[]>([]);

  /** The widget's HTML: undefined while loading, null when it does not exist. Reactive. */
  get(name: string): string | null | undefined {
    if (!this.files.has(name)) this.load(name);
    return this.files.get(name);
  }

  private load(name: string) {
    if (this.loading.has(name)) return;
    const p = api
      .get<{ html: string }>(`/api/html-widgets/${name.split('/').map(encodeURIComponent).join('/')}`)
      .then((r) => void this.files.set(name, r.html))
      .catch((e) => void this.files.set(name, e instanceof ApiError && e.status === 404 ? null : null))
      .finally(() => this.loading.delete(name));
    this.loading.set(name, p);
  }

  async refreshList() {
    try {
      this.list = await api.get<WidgetInfo[]>('/api/html-widgets');
    } catch {}
  }

  /** The server says this widget changed (saved, renamed, deleted): read it again. */
  changed(name: string) {
    this.files.delete(name);
    this.loading.delete(name);
    this.refreshList();
  }
}

export const htmlWidgets = new HtmlWidgets();
