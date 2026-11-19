import { flows } from '../stores/flows.svelte';
import { channelNames, linkMap, type LinkGroup } from './links';

/** The project's link groups (flow tabs share one namespace, each subflow has its own) and what they link to. */
class LinkState {
  groups: LinkGroup[] = $derived([
    ...flows.tabs
      .filter((t) => t.kind === 'flow')
      .map((t) => ({ id: t.id, label: t.label, shared: true, nodes: t.nodes })),
    ...flows.subflows.map((s) => ({ id: s.id, label: s.label, shared: false, nodes: s.nodes })),
  ]);
  map = $derived(linkMap(this.groups));
  channels: string[] = $derived(channelNames(this.groups));
}

export const links = new LinkState();
