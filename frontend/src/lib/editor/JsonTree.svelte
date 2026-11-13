<script lang="ts">
  import JsonTree from './JsonTree.svelte';

  let { value, name, depth = 0 }: { value: unknown; name?: string; depth?: number } = $props();

  const isObj = $derived(value !== null && typeof value === 'object');
  const entries = $derived(isObj ? Object.entries(value as object) : []);
  let open = $state(false);
  $effect.pre(() => {
    open = depth < 1;
  });

  function fmt(v: unknown): string {
    if (typeof v === 'string') return JSON.stringify(v);
    return String(v);
  }
  function kind(v: unknown): string {
    if (v === null) return 'null';
    return typeof v;
  }
  const summary = $derived(
    Array.isArray(value) ? `array[${entries.length}]` : `{${entries.length > 0 ? '…' : ''}}`,
  );
</script>

<div class="row" style="padding-left: {depth * 14}px">
  {#if isObj}
    <button class="toggle" onclick={() => (open = !open)}>
      <span class="caret" class:open>▸</span>
      {#if name !== undefined}<span class="key">{name}</span><span class="colon">:</span>{/if}
      <span class="summary">{summary}</span>
    </button>
  {:else}
    <span class="leaf">
      {#if name !== undefined}<span class="key">{name}</span><span class="colon">:</span>{/if}
      <span class="v {kind(value)}">{fmt(value)}</span>
    </span>
  {/if}
</div>
{#if isObj && open}
  {#each entries as [k, v] (k)}
    <JsonTree value={v} name={k} depth={depth + 1} />
  {/each}
{/if}

<style>
  .row {
    font-family: var(--font-mono);
    font-size: 11.5px;
    line-height: 1.65;
  }
  .toggle {
    display: inline-flex;
    gap: 4px;
    border: 0;
    padding: 0;
    background: none;
    font: inherit;
    color: inherit;
  }
  .leaf {
    display: inline-flex;
    gap: 4px;
    padding-left: 13px;
    word-break: break-all;
  }
  .caret {
    display: inline-block;
    width: 9px;
    color: var(--text-3);
    transition: rotate var(--dur-fast) var(--ease);
  }
  .caret.open {
    rotate: 90deg;
  }
  .key {
    color: var(--text-2);
  }
  .colon {
    color: var(--text-3);
    margin-right: 2px;
  }
  .summary {
    color: var(--text-3);
  }
  .string {
    color: var(--ok);
  }
  .number {
    color: var(--cat-function);
  }
  .boolean {
    color: var(--cat-logic);
  }
  .null,
  .undefined {
    color: var(--text-3);
  }
</style>
