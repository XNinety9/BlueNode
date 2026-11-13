<script lang="ts">
  import { live } from '../../stores/live.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const text = $derived(String(live.values.get(nodeId) ?? '—'));
</script>

<div class="text-wrap">
  {#key text}
    <span class="text">{text}</span>
  {/key}
</div>

<style>
  .text-wrap {
    width: 100%;
    height: 100%;
    min-width: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 var(--space-3);
    container-type: inline-size;
  }

  .text {
    display: block;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    text-align: center;
    font-size: clamp(18px, 11cqi, 32px);
    font-weight: 600;
    line-height: 1.25;
    color: var(--text);
    animation: flash 600ms var(--ease);
  }

  @keyframes flash {
    0% {
      color: var(--accent);
    }
    100% {
      color: var(--text);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .text {
      animation: none;
    }
  }
</style>
