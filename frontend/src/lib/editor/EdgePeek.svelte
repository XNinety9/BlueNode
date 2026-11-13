<script lang="ts">
  import { fade } from 'svelte/transition';
  import { peek } from './peek.svelte';
  import { live } from '../stores/live.svelte';
  import JsonTree from './JsonTree.svelte';

  const msg = $derived(peek.edgeId ? live.lastMsg.get(peek.edgeId) : undefined);
  const body = $derived.by(() => {
    if (!msg) return undefined;
    const { _msgid, ...rest } = msg;
    return rest;
  });

  let w = $state(0);
  let h = $state(0);
  // keep the popup inside the viewport, offset from the cursor
  const left = $derived(Math.min(peek.x + 16, window.innerWidth - w - 12));
  const top = $derived(peek.y + 18 + h > window.innerHeight - 12 ? peek.y - h - 14 : peek.y + 18);
</script>

{#if peek.edgeId}
  <div
    class="peek"
    style="left:{left}px; top:{top}px"
    bind:clientWidth={w}
    bind:clientHeight={h}
    transition:fade={{ duration: 100 }}
  >
    {#if body}
      <div class="head">
        <span class="label">Last message</span>
        {#if msg?._msgid}<span class="id mono">{msg._msgid}</span>{/if}
      </div>
      <JsonTree value={body} />
    {:else}
      <span class="label">No message yet</span>
    {/if}
  </div>
{/if}

<style>
  .peek {
    position: fixed;
    z-index: 60;
    min-width: 200px;
    max-width: 360px;
    max-height: 320px;
    overflow: hidden;
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    background: var(--surface);
    box-shadow: var(--shadow-lg);
    pointer-events: none;
  }
  .head {
    display: flex;
    justify-content: space-between;
    gap: var(--space-3);
    margin-bottom: 4px;
  }
  .id {
    font-size: 10.5px;
    color: var(--text-3);
  }
</style>
