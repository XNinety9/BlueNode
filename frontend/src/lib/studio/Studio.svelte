<script lang="ts">
  import { onMount } from 'svelte';
  import { Save, Download, Trash2, Code2, Circle } from '@lucide/svelte';
  import { studio } from '../stores/studio.svelte';
  import CodeEditor from '../editor/CodeEditor.svelte';
  import FileList from './FileList.svelte';
  import Preview from './Preview.svelte';
  import TestBench from './TestBench.svelte';

  let confirmDelete = $state(false);

  onMount(async () => {
    await studio.refresh();
    if (!studio.current && studio.files.length) await studio.open(studio.files[0].name);
  });

  const markers = $derived(
    (studio.report?.problems ?? [])
      .filter((p) => p.line)
      .map((p) => ({ line: p.line!, column: p.column, message: p.message, severity: p.kind === 'warning' ? ('warning' as const) : ('error' as const) })),
  );
  // runtime errors from the last test run are underlined too
  const runMarkers = $derived(
    (studio.result?.events ?? [])
      .filter((e) => e.kind === 'error' && e.line)
      .map((e) => {
        const err = e as { line: number; message: string };
        return { line: err.line, message: `test run: ${err.message}`, severity: 'error' as const };
      }),
  );
</script>

<div class="studio">
  <FileList />

  <div class="center">
    {#if studio.current}
      <div class="toolbar">
        <Code2 size={15} />
        <span class="file mono">nodes/{studio.current}.py</span>
        {#if studio.dirty}<span class="dirty" title="Unsaved changes"><Circle size={8} fill="currentColor" /></span>{/if}
        <span class="spacer"></span>
        <a class="btn btn-ghost" href="/api/studio/nodes/{studio.current}/export" download title="Download a pip-installable plugin (zip)">
          <Download size={14} /> Export as plugin
        </a>
        {#if confirmDelete}
          <button class="btn danger" onclick={() => ((confirmDelete = false), studio.remove())}>Delete file?</button>
          <button class="btn btn-ghost" onclick={() => (confirmDelete = false)}>Cancel</button>
        {:else}
          <button class="btn btn-ghost btn-icon" title="Delete node file" onclick={() => (confirmDelete = true)}><Trash2 size={14} /></button>
        {/if}
        <button class="btn" class:btn-primary={studio.dirty} disabled={studio.saving} onclick={() => studio.save()} title="Save (Ctrl+S)">
          <Save size={14} /> Save
        </button>
      </div>
      <div class="editor">
        {#key studio.current}
          <CodeEditor
            value={studio.code}
            onchange={(v) => studio.setCode(v)}
            onsave={() => studio.save()}
            markers={[...markers, ...runMarkers]}
            reveal={studio.reveal}
            height="100%"
          />
        {/key}
      </div>
    {:else}
      <div class="welcome">
        <Code2 size={34} strokeWidth={1.4} />
        <h2>Node Studio</h2>
        <p>
          Write your own nodes in Python, see them as they will appear in the editor, and test them —
          without leaving BlueNode. Nodes are saved in the project's <code>nodes/</code> folder and appear in the
          palette as soon as they are valid.
        </p>
        <p class="sub">Create one with <b>+</b> in the left panel.</p>
      </div>
    {/if}
  </div>

  <Preview />

  <div class="bottom">
    <TestBench />
  </div>
</div>

<style>
  .studio {
    display: grid;
    grid-template-columns: 220px minmax(0, 1fr) 340px;
    grid-template-rows: minmax(0, 1fr) minmax(220px, 38%);
    height: 100%;
    background: var(--bg);
  }
  .studio > :global(.files) {
    grid-row: 1 / 3;
  }
  .center {
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
  }
  .bottom {
    grid-column: 2 / 4;
    display: grid;
    min-height: 0;
  }
  .toolbar {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    height: 44px;
    padding: 0 var(--space-3);
    border-bottom: 1px solid var(--border);
    background: var(--surface);
    color: var(--text-2);
  }
  .file {
    font-size: 12.5px;
    color: var(--text);
  }
  .dirty {
    display: flex;
    color: var(--accent);
  }
  .spacer {
    flex: 1;
  }
  a.btn {
    text-decoration: none;
  }
  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }
  .editor {
    flex: 1;
    min-height: 0;
    padding: var(--space-2);
  }
  .editor :global(.code) {
    border-radius: var(--radius-md);
  }
  .welcome {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: var(--space-2);
    height: 100%;
    max-width: 520px;
    margin: 0 auto;
    padding: var(--space-5);
    text-align: center;
    color: var(--text-2);
  }
  .welcome h2 {
    margin: var(--space-2) 0 0;
    color: var(--text);
  }
  .welcome p {
    margin: 0;
    font-size: var(--text-sm);
    line-height: 1.6;
  }
  .welcome .sub {
    color: var(--text-3);
  }
  code {
    font-family: var(--font-mono);
    font-size: 12px;
  }
</style>
