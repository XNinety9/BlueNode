<script lang="ts">
  import { fade, scale } from 'svelte/transition';
  import { Plus, FileCode2, CircleAlert, FlaskConical, X, LayoutTemplate, Lock } from '@lucide/svelte';
  import { api } from '../api';
  import { studio } from '../stores/studio.svelte';
  import { htmlWidgets } from '../stores/htmlwidgets.svelte';

  interface Template {
    id: string;
    label: string;
    description: string;
  }

  let creating = $state<'node' | 'widget' | null>(null);
  let name = $state('');
  let template = $state('transform');
  let templates = $state<Template[]>([]);
  let error = $state('');

  const valid = $derived(creating === 'widget' ? /^[a-z][a-z0-9_-]{0,63}$/.test(name) : /^[a-z][a-z0-9_]{0,40}$/.test(name));
  const projectWidgets = $derived(htmlWidgets.list.filter((w) => !w.pack));
  const packWidgets = $derived(htmlWidgets.list.filter((w) => w.pack));

  $effect(() => {
    htmlWidgets.refreshList();
  });

  async function openDialog(kind: 'node' | 'widget') {
    creating = kind;
    name = '';
    error = '';
    templates = await api.get<Template[]>(kind === 'widget' ? '/api/studio/widget-templates' : '/api/studio/templates');
    template = templates[0]?.id ?? '';
  }

  async function create() {
    if (!valid) return;
    try {
      if (creating === 'widget') await studio.createWidget(name, template);
      else await studio.create(name, template);
      creating = null;
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<aside class="files">
  <div class="head">
    <span class="label">Project nodes</span>
    <button class="btn btn-ghost btn-icon" title="New node" onclick={() => openDialog('node')}><Plus size={16} /></button>
  </div>

  <div class="list">
    {#each studio.files as f (f.name)}
      <button class="file" class:active={studio.mode === 'node' && studio.current === f.name} onclick={() => studio.open(f.name)}>
        <FileCode2 size={15} />
        <span class="nm">{f.name}.py</span>
        {#if f.cases}<span class="cases" title="{f.cases} test case(s)"><FlaskConical size={11} />{f.cases}</span>{/if}
        {#if !f.ok}<span class="bad" title={f.problems[0]?.message ?? 'not loaded'}><CircleAlert size={14} /></span>{/if}
      </button>
    {:else}
      <div class="empty">
        <p>No custom node yet.</p>
        <button class="btn btn-primary" onclick={() => openDialog('node')}><Plus size={15} /> New node</button>
      </div>
    {/each}
  </div>

  <div class="head sub">
    <span class="label">Widgets</span>
    <button class="btn btn-ghost btn-icon" title="New dashboard widget" onclick={() => openDialog('widget')}><Plus size={16} /></button>
  </div>
  <div class="list widgets">
    {#each [...projectWidgets, ...packWidgets] as w (w.name)}
      <button
        class="file"
        class:active={studio.mode === 'widget' && studio.widget === w.name}
        onclick={() => studio.openWidget(w.name)}
        title={w.pack ? `from the pack ${w.pack} (read-only)` : w.owner === 'ai' ? 'made by an AI' : undefined}
      >
        <LayoutTemplate size={15} />
        <span class="nm">{w.name}.html</span>
        {#if w.owner === 'ai'}<span class="tag">AI</span>{/if}
        {#if w.pack}<span class="cases"><Lock size={11} /></span>{/if}
      </button>
    {:else}
      <p class="hint">A dashboard widget with its own look: HTML, CSS and JavaScript in one file.</p>
    {/each}
  </div>
</aside>

{#if creating}
  <div class="overlay" transition:fade={{ duration: 120 }} onclick={() => (creating = null)} role="presentation"></div>
  <div class="dialog" role="dialog" aria-label={creating === 'widget' ? 'New widget' : 'New node'} transition:scale={{ start: 0.97, duration: 150 }}>
    <header>
      <h2>{creating === 'widget' ? 'New widget' : 'New node'}</h2>
      <button class="btn btn-ghost btn-icon" onclick={() => (creating = null)} aria-label="Close"><X size={16} /></button>
    </header>
    <label class="field">
      <span>File name</span>
      <!-- svelte-ignore a11y_autofocus -->
      <input
        class="input mono"
        placeholder={creating === 'widget' ? 'house-plan' : 'my_sensor'}
        bind:value={name}
        autofocus
        onkeydown={(e) => e.key === 'Enter' && create()}
      />
      <small class:err={name && !valid}>
        {#if name && !valid}
          lowercase letters, digits{creating === 'widget' ? ', - and _' : ' and _'}, starting with a letter
        {:else if creating === 'widget'}
          widgets/{name || 'house-plan'}.html
        {:else}
          nodes/{name || 'my_sensor'}.py
        {/if}
      </small>
    </label>
    <div class="field">
      <span>Start from</span>
      <div class="templates">
        {#each templates as t (t.id)}
          <button class="tpl" class:on={template === t.id} onclick={() => (template = t.id)}>
            <b>{t.label}</b>
            <span>{t.description}</span>
          </button>
        {/each}
      </div>
    </div>
    {#if error}<p class="error">{error}</p>{/if}
    <footer>
      <button class="btn" onclick={() => (creating = null)}>Cancel</button>
      <button class="btn btn-primary" disabled={!valid} onclick={create}>Create</button>
    </footer>
  </div>
{/if}

<style>
  .files {
    display: flex;
    flex-direction: column;
    min-height: 0;
    background: var(--surface);
    border-right: 1px solid var(--border);
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 44px;
    padding: 0 var(--space-2) 0 var(--space-4);
    border-bottom: 1px solid var(--border);
  }
  .head.sub {
    border-top: 1px solid var(--border);
  }
  .list.widgets {
    flex: 0 1 auto;
    max-height: 45%;
  }
  .hint {
    margin: 4px 10px;
    color: var(--text-3);
    font-size: var(--text-xs);
    line-height: 1.5;
  }
  .tag {
    margin-left: auto;
    padding: 0 5px;
    border-radius: 4px;
    background: var(--accent-soft);
    color: var(--accent);
    font-size: 10px;
    font-weight: 600;
  }
  .list {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-2);
  }
  .file {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    height: 34px;
    padding: 0 10px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    font-size: var(--text-sm);
    text-align: left;
  }
  .file:hover {
    background: var(--surface-hover);
    color: var(--text);
  }
  .file.active {
    background: var(--accent-soft);
    color: var(--text);
  }
  .file.active :global(svg) {
    color: var(--accent);
  }
  .nm {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    font-family: var(--font-mono);
    font-size: 12px;
  }
  .cases {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    color: var(--text-3);
    font-size: 10.5px;
  }
  .bad {
    display: flex;
    color: var(--danger);
  }
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-6) var(--space-3);
    color: var(--text-3);
    font-size: var(--text-sm);
    text-align: center;
  }
  .empty p {
    margin: 0;
  }

  .overlay {
    position: fixed;
    inset: 0;
    z-index: 50;
    background: var(--overlay);
  }
  .dialog {
    position: fixed;
    top: 12vh;
    left: 50%;
    translate: -50% 0;
    z-index: 51;
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
    width: min(620px, calc(100vw - 32px));
    padding: var(--space-5);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    background: var(--surface);
    box-shadow: var(--shadow-lg);
  }
  header,
  footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  footer {
    justify-content: flex-end;
    gap: var(--space-2);
  }
  h2 {
    margin: 0;
    font-size: var(--text-lg);
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .field > span {
    font-size: var(--text-sm);
    font-weight: 550;
    color: var(--text-2);
  }
  small {
    color: var(--text-3);
    font-family: var(--font-mono);
    font-size: 11px;
  }
  small.err,
  .error {
    color: var(--danger);
  }
  .error {
    margin: 0;
    font-size: var(--text-sm);
  }
  .templates {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: var(--space-2);
  }
  .tpl {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    background: var(--surface-2);
    text-align: left;
    font-size: var(--text-sm);
  }
  .tpl span {
    color: var(--text-3);
    font-size: 11.5px;
    line-height: 1.35;
  }
  .tpl:hover {
    border-color: var(--border-strong);
  }
  .tpl.on {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .btn:disabled {
    opacity: 0.5;
    cursor: default;
  }
</style>
