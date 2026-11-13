// Filters of the debug console, shared so other parts of the UI
// (e.g. the Inspector's "Show messages") can drive it.
import { SvelteSet } from 'svelte/reactivity';
import { ui } from './ui.svelte';
import type { DebugEntry } from './live.svelte';

class ConsoleFilter {
  /** 'all' = every node output; 'debug' = only what Debug nodes receive */
  source = $state<'all' | 'debug'>('all');
  /** selected node ids — empty means "all nodes" */
  nodes = new SvelteSet<string>();
  text = $state('');
  currentFlowOnly = $state(false);

  get active(): boolean {
    return this.nodes.size > 0 || this.text !== '' || this.currentFlowOnly || this.source !== 'all';
  }

  matches(d: DebugEntry, activeTabId: string): boolean {
    if (this.source === 'debug' && d.kind !== 'debug') return false;
    if (this.currentFlowOnly && d.tabId !== activeTabId) return false;
    if (this.nodes.size && !this.nodes.has(d.nodeId)) return false;
    if (this.text) {
      const q = this.text.toLowerCase();
      const hay = `${d.nodeName} ${d.topic ?? ''} ${JSON.stringify(d.value.payload ?? '')}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }

  /** Show only this node's messages in the console. */
  only(nodeId: string) {
    this.nodes.clear();
    this.nodes.add(nodeId);
    this.source = 'all';
    ui.sideTab = 'debug';
    ui.sideOpen = true;
  }

  reset() {
    this.nodes.clear();
    this.text = '';
    this.currentFlowOnly = false;
    this.source = 'all';
  }
}

export const consoleFilter = new ConsoleFilter();
