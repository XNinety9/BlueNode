<script lang="ts">
  // A dashboard card's HTML widget: the node's file, its live value, its interactions.
  import { flows } from '../../stores/flows.svelte';
  import { live } from '../../stores/live.svelte';
  import { htmlWidgets } from '../../stores/htmlwidgets.svelte';
  import { findType } from '../../catalog.svelte';
  import { htmlWidgetName, publicConfig } from '../htmlwidget';
  import HtmlFrame from './HtmlFrame.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const type = $derived(findType(flows.findNode(nodeId)?.data.type ?? ''));
  const name = $derived(htmlWidgetName(type?.widget, config));
  const html = $derived(name ? htmlWidgets.get(name) : null);
  const shown = $derived(publicConfig(config, type?.config));
</script>

{#if !name}
  <div class="note">Choose a widget in the node's settings</div>
{:else if html === null}
  <div class="note">widget {name} not found</div>
{:else if html !== undefined}
  <HtmlFrame {html} value={live.values.get(nodeId)} config={shown} onsend={(v) => live.widgetSend(nodeId, v)}
    onset={(topic, v) => live.widgetSet(nodeId, topic, v)}
  />
{/if}

<style>
  .note {
    display: grid;
    place-items: center;
    height: 100%;
    color: var(--text-3);
    font-size: var(--text-sm);
    text-align: center;
  }
</style>
