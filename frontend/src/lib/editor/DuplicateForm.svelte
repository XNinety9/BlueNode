<script lang="ts">
  import { duplicateToCustomise } from './paletteactions';

  // A small inline form: the label of the copy (default "My <label>"), then the copy opens in the Studio.
  let {
    type,
    label,
    onclose,
  }: {
    type: string;
    label: string;
    onclose: () => void;
  } = $props();

  // the default label is the one the form starts with; the user edits it from there
  // svelte-ignore state_referenced_locally
  let name = $state(`My ${label}`);
  let busy = $state(false);
  let error = $state('');

  async function create() {
    const text = name.trim();
    if (!text || busy) return;
    busy = true;
    error = '';
    try {
      await duplicateToCustomise(type, text);
      onclose();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }
</script>

<form
  class="dup"
  onsubmit={(e) => {
    e.preventDefault();
    create();
  }}
>
  <label>
    <span>Label of the copy</span>
    <!-- svelte-ignore a11y_autofocus -->
    <input
      class="input"
      bind:value={name}
      autofocus
      spellcheck="false"
      onkeydown={(e) => {
        if (e.key === 'Escape') {
          // only this form closes: the dialog around it stays open
          e.stopPropagation();
          onclose();
        }
      }}
    />
  </label>
  <small>Its type is derived from the label. The original node is not changed.</small>
  {#if error}<p class="err">{error}</p>{/if}
  <div class="row">
    <button type="button" class="btn btn-ghost btn-sm" onclick={onclose}>Cancel</button>
    <button type="submit" class="btn btn-primary btn-sm" disabled={!name.trim() || busy}>{busy ? 'Creating…' : 'Duplicate'}</button>
  </div>
</form>

<style>
  .dup {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    background: var(--surface-2);
    font-size: var(--text-sm);
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--text-2);
  }
  small {
    color: var(--text-3);
    font-size: var(--text-xs);
  }
  .err {
    margin: 0;
    color: var(--danger);
  }
  .row {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
  }
</style>
