<script lang="ts">
  import { MousePointer2, LayoutDashboard, Copy, Trash2, ScrollText, BookOpen, Boxes, Pencil } from '@lucide/svelte';
  import { consoleFilter } from '../stores/console.svelte';
  import { flows } from '../stores/flows.svelte';
  import { ui } from '../stores/ui.svelte';
  import { typeOf } from '../catalog.svelte';
  import SchemaForm from './SchemaForm.svelte';
  import SubflowPanel from './SubflowPanel.svelte';

  const node = $derived(flows.selected);
  const t = $derived(node ? typeOf(node.data.type) : null);
  const sub = $derived(node ? flows.subflowOfType(node.data.type) : undefined);
  const selectedCount = $derived(flows.active?.nodes.filter((n) => n.selected).length ?? 0);

  function remove() {
    if (!node) return;
    const id = node.id;
    flows.checkpoint();
    flows.active.nodes = flows.active.nodes.filter((n) => n.id !== id);
    flows.active.edges = flows.active.edges.filter((e) => e.source !== id && e.target !== id);
    flows.selectedId = null;
    flows.markStructureChanged();
  }

  function duplicate() {
    if (!node) return;
    flows.addNode(node.data.type, { x: node.position.x + 30, y: node.position.y + 70 }, structuredClone($state.snapshot(node.data.config)));
  }
</script>

{#if node && t}
  <div class="head" style="--cat: var(--cat-{t.category})">
    <div class="icon"><t.icon size={18} /></div>
    <div class="meta">
      <div class="title">{node.data.config.name || t.label}</div>
      <div class="sub">{t.label} · <span class="mono">{node.id}</span></div>
    </div>
    <div class="tools">
      <button class="btn btn-ghost btn-icon" title="Help" onclick={() => ui.showHelp(node.data.type)}>
        <BookOpen size={15} />
      </button>
      <button class="btn btn-ghost btn-icon" title="Show this node's messages" onclick={() => consoleFilter.only(node.id)}>
        <ScrollText size={15} />
      </button>
      <button class="btn btn-ghost btn-icon" title="Duplicate" onclick={duplicate}><Copy size={15} /></button>
      <button class="btn btn-ghost btn-icon danger" title="Delete" onclick={remove}><Trash2 size={15} /></button>
    </div>
  </div>
  <p class="desc">{t.description}</p>

  {#if t.widget}
    <button class="widget-link" onclick={() => ui.setView('dashboard')}>
      <LayoutDashboard size={15} />
      <span>Shown on dashboard page <b>{node.data.config.group ?? 'Living room'}</b></span>
      <span class="go">Open →</span>
    </button>
  {/if}

  {#if sub}
    <button class="widget-link sub" onclick={() => flows.openSubflow(sub.id)}>
      <Pencil size={15} />
      <span>Instance of subflow <b>{sub.label}</b></span>
      <span class="go">Edit →</span>
    </button>
  {/if}

  {#if selectedCount > 1}
    <button class="widget-link sub" onclick={() => flows.selectionToSubflow()}>
      <Boxes size={15} />
      <span>{selectedCount} nodes selected</span>
      <span class="go">Group into subflow</span>
    </button>
  {/if}

  {#key node.id}
    <SchemaForm
      nodeId={node.id}
      schema={t.config}
      values={node.data.config}
      serverErrors={flows.configErrors[node.id]}
      onchange={(k, v) => {
        flows.updateConfig(node.id, k, v);
        flows.validateSelected();
      }}
    />
  {/key}
{:else if flows.active?.kind === 'subflow'}
  <SubflowPanel sf={flows.active} />
{:else}
  <div class="none">
    <MousePointer2 size={28} strokeWidth={1.5} />
    <p class="t">No node selected</p>
    <p>Select a node on the canvas to edit its configuration.</p>
  </div>
{/if}

<style>
  .head {
    display: flex;
    align-items: center;
    gap: var(--space-3);
  }
  .icon {
    display: grid;
    place-items: center;
    width: 40px;
    height: 40px;
    border-radius: 11px;
    color: var(--cat);
    background: color-mix(in srgb, var(--cat) 14%, transparent);
  }
  .meta {
    flex: 1;
    min-width: 0;
  }
  .title {
    font-weight: 650;
    font-size: var(--text-lg);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sub {
    font-size: var(--text-xs);
    color: var(--text-3);
  }
  .tools {
    display: flex;
  }
  .danger:hover {
    color: var(--danger);
  }
  .desc {
    margin: var(--space-3) 0 var(--space-4);
    color: var(--text-2);
    font-size: var(--text-sm);
  }
  .widget-link {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    width: 100%;
    margin-bottom: var(--space-4);
    padding: 10px 12px;
    border: 1px solid color-mix(in srgb, var(--accent) 30%, var(--border));
    border-radius: var(--radius-md);
    background: var(--accent-soft);
    color: var(--text);
    font-size: var(--text-sm);
    text-align: left;
  }
  .widget-link :global(svg) {
    color: var(--accent);
  }
  .widget-link.sub {
    border-color: color-mix(in srgb, var(--cat-subflows) 35%, var(--border));
    background: color-mix(in srgb, var(--cat-subflows) 8%, transparent);
  }
  .widget-link.sub :global(svg),
  .sub .go {
    color: var(--cat-subflows);
  }
  .go {
    margin-left: auto;
    color: var(--accent);
    font-weight: 600;
  }
  .none {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 60px var(--space-4);
    text-align: center;
    color: var(--text-3);
    font-size: var(--text-sm);
  }
  .none p {
    margin: 4px 0;
  }
  .none .t {
    margin-top: var(--space-3);
    color: var(--text-2);
    font-weight: 600;
    font-size: var(--text-md);
  }
</style>
