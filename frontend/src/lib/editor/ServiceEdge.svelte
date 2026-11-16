<script lang="ts">
  // A service wire: a server feeding a node's service port. No messages travel on it.
  import { BaseEdge, getBezierPath, type EdgeProps } from '@xyflow/svelte';

  let { id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, selected }: EdgeProps = $props();

  const path = $derived(getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition })[0]);
</script>

<BaseEdge {id} {path} class="service-edge {selected ? 'selected' : ''}" interactionWidth={14} />

<style>
  :global(.svelte-flow__edge-path.service-edge) {
    stroke: var(--cat-servers);
    stroke-width: 1.6;
    stroke-dasharray: 5 4;
    opacity: 0.75;
  }
  :global(.svelte-flow__edge-path.service-edge.selected) {
    stroke-width: 2.4;
    opacity: 1;
  }
</style>
