<script lang="ts">
  import { SvelteFlowProvider } from '@xyflow/svelte';
  import FlowView from './FlowView.svelte';
  import { flows } from '../../stores/flows.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  /** the chosen tab, or the one this node sits in */
  const tabId = $derived(
    String(config.flow || '') || flows.tabs.find((t) => t.nodes.some((n) => n.id === nodeId))?.id || null,
  );
</script>

<SvelteFlowProvider>
  <FlowView {tabId} interactive={config.interactive !== false} self={nodeId} />
</SvelteFlowProvider>
