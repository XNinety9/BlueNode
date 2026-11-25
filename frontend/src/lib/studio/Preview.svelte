<script lang="ts">
  import type { Component } from 'svelte';
  import { Box, CircleAlert, TriangleAlert, CircleCheck, LoaderCircle } from '@lucide/svelte';
  import { resolveIcon } from '../catalog.svelte';
  import { studio } from '../stores/studio.svelte';
  import SchemaForm from '../editor/SchemaForm.svelte';
  import Markdown from '../help/Markdown.svelte';
  import WidgetPreview from './WidgetPreview.svelte';
  import NodeWidgetPreview from './NodeWidgetPreview.svelte';

  const n = $derived(studio.node);
  let Icon = $state<Component>(Box);
  $effect(() => {
    const name = n?.icon;
    if (name) resolveIcon(name).then((c) => (Icon = c));
  });

  const top = (i: number, count: number) => `${((i + 1) / (count + 1)) * 100}%`;
  const problems = $derived(studio.report?.problems ?? []);
</script>

<aside class="preview">
  <div class="head">
    <span class="label">Preview</span>
    {#if studio.mode === 'widget'}
      <span class="state">live</span>
    {:else if studio.validating}
      <span class="state"><LoaderCircle size={13} class="spin" /> checking…</span>
    {:else if studio.report?.ok}
      <span class="state ok"><CircleCheck size={13} /> valid</span>
    {:else if studio.report}
      <span class="state bad"><CircleAlert size={13} /> {studio.errors.length} error{studio.errors.length > 1 ? 's' : ''}</span>
    {/if}
  </div>

  <div class="body">
    {#if studio.mode === 'widget'}
      <WidgetPreview />
    {:else}
    {#if (studio.report?.nodes.length ?? 0) > 1}
      <div class="types">
        {#each studio.report!.nodes as t (t.type)}
          <button class:on={n?.type === t.type} onclick={() => (studio.selectedType = t.type)}>{t.label || t.type}</button>
        {/each}
      </div>
    {/if}

    {#if n}
      <div class="stage" class:stale={studio.stale} title={studio.stale ? 'Last valid version — fix the errors to update' : undefined}>
        <div class="node" style="--cat: var(--cat-{n.category}, var(--cat-common))">
          {#if n.inputs > 0}<span class="port in"></span>{/if}
          <span class="icon"><Icon size={16} strokeWidth={2.1} /></span>
          <span class="name">{n.label || n.type}</span>
          {#each Array(n.outputs) as _, i}
            <span class="port out" style="top: {top(i, n.outputs)}"></span>
            {#if n.outputLabels && n.outputs > 1}
              <span class="out-label" style="top: {top(i, n.outputs)}">{n.outputLabels[i]}</span>
            {/if}
          {/each}
        </div>
      </div>
      <dl class="meta">
        <dt>type</dt>
        <dd class="mono">{n.type}</dd>
        <dt>category</dt>
        <dd>{n.category}</dd>
        <dt>ports</dt>
        <dd>{n.inputs} in · {n.outputs} out</dd>
      </dl>
      {#if n.description}<p class="desc">{n.description}</p>{/if}
    {/if}

    {#if problems.length}
      <ul class="problems">
        {#each problems as p}
          <li class={p.kind}>
            <button onclick={() => studio.goto(p.line)} disabled={!p.line}>
              {#if p.kind === 'warning'}<TriangleAlert size={13} />{:else}<CircleAlert size={13} />{/if}
              <span>{p.message}</span>
              {#if p.line}<span class="ln">line {p.line}</span>{/if}
            </button>
          </li>
        {/each}
      </ul>
    {/if}

    {#if n}
      <section>
        <h3 class="label">Help <span>the class docstring, in Markdown</span></h3>
        {#if n.help}
          <div class="help-box"><Markdown source={n.help} /></div>
        {:else}
          <p class="desc">No docstring yet: write one under <code>class …(Node):</code> — it becomes the help shown in the editor.</p>
        {/if}
      </section>
      <section>
        <h3 class="label">Configuration <span>used by the test bench</span></h3>
        {#key n.type}
          <SchemaForm
            schema={n.config}
            values={studio.config}
            onchange={(k, v) => (studio.config = { ...studio.config, [k]: v })}
          />
        {/key}
      </section>
      {#if n.widget?.startsWith('html:')}
        <NodeWidgetPreview name={n.widget.slice(5)} />
      {/if}
    {/if}
    {/if}
  </div>
</aside>

<style>
  .preview {
    display: flex;
    flex-direction: column;
    min-height: 0;
    background: var(--surface);
    border-left: 1px solid var(--border);
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 44px;
    padding: 0 var(--space-4);
    border-bottom: 1px solid var(--border);
  }
  .state {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: var(--text-xs);
    font-weight: 600;
    color: var(--text-3);
  }
  .state.ok {
    color: var(--ok);
  }
  .state.bad {
    color: var(--danger);
  }
  .state :global(.spin) {
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin {
    to {
      rotate: 360deg;
    }
  }
  .body {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-4);
  }

  .types {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-bottom: var(--space-3);
  }
  .types button {
    padding: 4px 10px;
    border: 1px solid var(--border);
    border-radius: 999px;
    background: none;
    font-size: var(--text-xs);
  }
  .types button.on {
    border-color: var(--accent);
    color: var(--accent);
    background: var(--accent-soft);
  }

  .stage {
    display: grid;
    place-items: center;
    height: 110px;
    border-radius: var(--radius-md);
    background-color: var(--bg-canvas);
    background-image: radial-gradient(var(--grid-dot) 1.2px, transparent 1.2px);
    background-size: 18px 18px;
  }
  .stage.stale {
    opacity: 0.5;
    filter: grayscale(0.6);
  }
  .node {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 170px;
    height: 48px;
    padding: 0 14px 0 6px;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: var(--surface);
    box-shadow: var(--shadow-md);
  }
  .icon {
    display: grid;
    place-items: center;
    width: 34px;
    height: 34px;
    border-radius: 9px;
    color: var(--cat);
    background: color-mix(in srgb, var(--cat) 14%, transparent);
  }
  .name {
    font-size: 13px;
    font-weight: 600;
  }
  .port {
    position: absolute;
    width: 11px;
    height: 11px;
    border: 2px solid var(--surface);
    border-radius: 50%;
    background: var(--border-strong);
    translate: 0 -50%;
  }
  .port.in {
    left: -6px;
    top: 50%;
  }
  .port.out {
    right: -6px;
  }
  .out-label {
    position: absolute;
    left: calc(100% + 10px);
    translate: 0 -120%;
    font-size: 10px;
    color: var(--text-3);
    white-space: nowrap;
  }

  .meta {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 4px 12px;
    margin: var(--space-3) 0 0;
    font-size: var(--text-sm);
  }
  dt {
    color: var(--text-3);
  }
  dd {
    margin: 0;
  }
  .desc {
    margin: var(--space-2) 0 0;
    color: var(--text-2);
    font-size: var(--text-sm);
  }

  .problems {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin: var(--space-3) 0 0;
    padding: 0;
    list-style: none;
  }
  .problems button {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    width: 100%;
    padding: 6px 8px;
    border: 1px solid color-mix(in srgb, var(--danger) 35%, var(--border));
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--danger) 7%, transparent);
    color: var(--text);
    font-size: 12px;
    text-align: left;
  }
  .problems li.warning button {
    border-color: color-mix(in srgb, var(--warn) 35%, var(--border));
    background: color-mix(in srgb, var(--warn) 7%, transparent);
  }
  .problems :global(svg) {
    flex: none;
    margin-top: 1px;
    color: var(--danger);
  }
  .problems li.warning :global(svg) {
    color: var(--warn);
  }
  .problems button:disabled {
    cursor: default;
  }
  .ln {
    margin-left: auto;
    flex: none;
    color: var(--text-3);
    font-family: var(--font-mono);
    font-size: 10.5px;
  }

  section {
    margin-top: var(--space-5);
  }
  .help-box {
    max-height: 340px;
    overflow-y: auto;
    padding: var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    background: var(--surface-2);
  }
  code {
    font-family: var(--font-mono);
    font-size: 11.5px;
  }
  h3 {
    display: flex;
    align-items: baseline;
    gap: 6px;
    margin: 0 0 var(--space-3);
  }
  h3 span {
    text-transform: none;
    letter-spacing: 0;
    font-weight: 400;
  }
</style>
