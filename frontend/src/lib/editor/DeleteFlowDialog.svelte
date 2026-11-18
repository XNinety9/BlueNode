<script lang="ts">
  import { fade, scale } from 'svelte/transition';
  import { Trash2, TriangleAlert } from '@lucide/svelte';
  import { flows } from '../stores/flows.svelte';
  import { tabDeletion } from './tabdeletion';

  let { id, onclose }: { id: string; onclose: () => void } = $props();

  const tab = $derived(flows.tabs.find((t) => t.id === id));
  const info = $derived(tab ? tabDeletion(tab, flows.tabs) : null);
  const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

  function confirm() {
    flows.deleteTab(id);
    onclose();
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />

{#if tab && info}
  <div class="overlay" transition:fade={{ duration: 120 }} onclick={onclose} role="presentation"></div>
  <div class="dialog" role="dialog" aria-modal="true" aria-label="Delete flow" transition:scale={{ start: 0.97, duration: 150 }}>
    <header>
      <Trash2 size={18} />
      <h2>Delete “{tab.label}”?</h2>
    </header>
    <div class="body">
      {#if !info.allowed}
        <p>This is the only flow tab: a project keeps at least one. Add another tab first.</p>
      {:else}
        <p>
          {info.nodes ? `The flow and its ${plural(info.nodes, 'node')} are removed.` : 'The flow is empty.'}
          It is deleted from the project at the next Deploy.
        </p>
        {#if info.brokenShortcuts}
          <p class="warn">
            <TriangleAlert size={16} />
            <span>
              {plural(info.brokenShortcuts, 'shortcut')} in other tabs {info.brokenShortcuts === 1 ? 'uses' : 'use'}
              {info.servers.length === 1 ? 'its server' : 'its servers'}
              <b>{info.servers.join(', ')}</b>: {info.brokenShortcuts === 1 ? 'it' : 'they'} will stop working.
            </span>
          </p>
        {/if}
      {/if}
    </div>
    <footer>
      <button class="btn btn-ghost" onclick={onclose}>Cancel</button>
      {#if info.allowed}
        <button class="btn btn-danger" onclick={confirm} use:focusOnMount>Delete flow</button>
      {/if}
    </footer>
  </div>
{/if}

<script lang="ts" module>
  /** The confirm button takes the focus: Enter deletes, Escape cancels. */
  function focusOnMount(el: HTMLElement) {
    el.focus();
  }
</script>

<style>
  .overlay {
    position: fixed;
    inset: 0;
    background: var(--overlay);
    backdrop-filter: blur(2px);
    z-index: 50;
  }
  .dialog {
    position: fixed;
    top: 18vh;
    left: 50%;
    translate: -50% 0;
    width: min(440px, calc(100vw - 32px));
    display: flex;
    flex-direction: column;
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    background: var(--surface);
    box-shadow: var(--shadow-lg);
    z-index: 51;
  }
  header {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-4);
    border-bottom: 1px solid var(--border);
    color: var(--danger);
  }
  h2 {
    margin: 0;
    font-size: var(--text-md, 15px);
    font-weight: 600;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  .body {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-4);
    color: var(--text-2);
    font-size: var(--text-sm);
    line-height: 1.5;
  }
  .body p {
    margin: 0;
  }
  .warn {
    display: flex;
    gap: var(--space-2);
    align-items: flex-start;
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius, 8px);
    background: color-mix(in srgb, var(--danger) 10%, transparent);
    color: var(--text);
  }
  .warn :global(svg) {
    flex: none;
    margin-top: 2px;
    color: var(--danger);
  }
  footer {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    padding: var(--space-3) var(--space-4);
    border-top: 1px solid var(--border);
  }
  .btn-danger {
    background: var(--danger);
    border-color: var(--danger);
    color: #fff;
  }
  .btn-danger:hover {
    filter: brightness(0.93);
  }
</style>
