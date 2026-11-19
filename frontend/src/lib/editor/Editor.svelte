<script lang="ts">
  import { SvelteFlowProvider } from '@xyflow/svelte';
  import { SlidersVertical, Bug, PanelRightClose, PanelRightOpen, BookOpen } from '@lucide/svelte';
  import Palette from './Palette.svelte';
  import FlowCanvas from './FlowCanvas.svelte';
  import Inspector from './Inspector.svelte';
  import DebugPanel from './DebugPanel.svelte';
  import HelpPanel from '../help/HelpPanel.svelte';
  import { live } from '../stores/live.svelte';
  import { flows } from '../stores/flows.svelte';
  import { ui } from '../stores/ui.svelte';
  import { SIDE_DEFAULT, clampSideWidth } from './sidewidth';

  // ids are monotonic, so this stays correct once the console buffer is capped
  const lastId = $derived(live.debug.at(-1)?.id ?? 0);
  let seen = $state(0);
  const unread = $derived(ui.sideTab === 'debug' ? 0 : Math.max(0, lastId - seen));
  $effect(() => {
    if (ui.sideTab === 'debug') seen = lastId;
  });

  // the right column is resized by dragging its left border (double-click: back to the default)
  let innerWidth = $state(window.innerWidth);
  let editorEl: HTMLDivElement | undefined = $state();
  let dragging = $state(false);
  const sideWidth = $derived(clampSideWidth(ui.sideWidth, innerWidth));

  function startResize(e: PointerEvent) {
    if (e.button !== 0 || !editorEl) return;
    e.preventDefault();
    const handle = e.currentTarget as HTMLElement;
    handle.setPointerCapture(e.pointerId);
    const right = editorEl.getBoundingClientRect().right;
    dragging = true;
    const move = (ev: PointerEvent) => ui.setSideWidth(clampSideWidth(right - ev.clientX, innerWidth));
    const stop = () => {
      dragging = false;
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', stop);
      handle.removeEventListener('pointercancel', stop);
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', stop);
    handle.addEventListener('pointercancel', stop);
  }

  function resizeByKey(e: KeyboardEvent) {
    const step = e.shiftKey ? 64 : 16;
    if (e.key === 'ArrowLeft') ui.setSideWidth(clampSideWidth(sideWidth + step, innerWidth));
    else if (e.key === 'ArrowRight') ui.setSideWidth(clampSideWidth(sideWidth - step, innerWidth));
    else return;
    e.preventDefault();
  }
</script>

<svelte:window bind:innerWidth />

<div
  class="editor"
  class:closed={!ui.sideOpen}
  class:dragging
  style:--side-w="{sideWidth}px"
  bind:this={editorEl}
>
  <Palette />

  <SvelteFlowProvider>
    <FlowCanvas
      onselect={() => {
        // the Help tab follows the selection; otherwise show the Inspector
        ui.helpType = null;
        if (ui.sideTab !== 'help') ui.sideTab = 'inspector';
        ui.sideOpen = true;
      }}
    />
  </SvelteFlowProvider>

  <aside class="side">
    {#if ui.sideOpen}
      <!-- a focusable separator is a widget (ARIA), which Svelte does not know: -->
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
      <div
        class="resizer"
        role="separator"
        aria-orientation="vertical"
        aria-label="Resize the side panel"
        aria-valuenow={sideWidth}
        tabindex="0"
        title="Drag to resize · double-click to reset"
        onpointerdown={startResize}
        ondblclick={() => ui.setSideWidth(SIDE_DEFAULT)}
        onkeydown={resizeByKey}
      ></div>
    {/if}
    <div class="side-tabs">
      <button class:active={ui.sideTab === 'inspector'} onclick={() => ((ui.sideTab = 'inspector'), (ui.sideOpen = true))}>
        <SlidersVertical size={14} /> Inspector
        {#if flows.selected}<span class="dot"></span>{/if}
      </button>
      <button class:active={ui.sideTab === 'debug'} onclick={() => ((ui.sideTab = 'debug'), (ui.sideOpen = true))}>
        <Bug size={14} /> Console
        {#if unread}<span class="count">{unread > 99 ? '99+' : unread}</span>{/if}
      </button>
      <button class:active={ui.sideTab === 'help'} onclick={() => ((ui.sideTab = 'help'), (ui.sideOpen = true))}>
        <BookOpen size={14} /> Help
      </button>
      <button class="collapse" onclick={() => (ui.sideOpen = !ui.sideOpen)} title={ui.sideOpen ? 'Collapse' : 'Expand'}>
        {#if ui.sideOpen}<PanelRightClose size={15} />{:else}<PanelRightOpen size={15} />{/if}
      </button>
    </div>
    {#if ui.sideOpen}
      <div class="side-body" class:pad={ui.sideTab === 'inspector'}>
        {#if ui.sideTab === 'inspector'}
          <Inspector />
        {:else if ui.sideTab === 'help'}
          <HelpPanel />
        {:else}
          <DebugPanel />
        {/if}
      </div>
    {/if}
  </aside>
</div>

<style>
  .editor {
    display: grid;
    grid-template-columns: 232px minmax(0, 1fr) var(--side-w, 380px);
    height: 100%;
    transition: grid-template-columns 260ms var(--ease);
  }
  .editor.dragging {
    transition: none;
    cursor: col-resize;
    user-select: none;
  }
  .editor.closed {
    grid-template-columns: 232px minmax(0, 1fr) 52px;
  }
  .side {
    position: relative;
    display: flex;
    flex-direction: column;
    min-height: 0;
    min-width: 0;
    background: var(--surface);
    border-left: 1px solid var(--border);
  }
  .resizer {
    position: absolute;
    top: 0;
    bottom: 0;
    left: -4px;
    width: 8px;
    cursor: col-resize;
    z-index: 5;
    touch-action: none;
  }
  .resizer::after {
    content: '';
    position: absolute;
    top: 0;
    bottom: 0;
    left: 3px;
    width: 2px;
    background: transparent;
    transition: background 150ms var(--ease);
  }
  .resizer:hover::after,
  .resizer:focus-visible::after,
  .dragging .resizer::after {
    background: var(--accent);
  }
  .resizer:focus-visible {
    outline: none;
  }
  .side-tabs {
    display: flex;
    align-items: center;
    gap: 2px;
    height: 40px;
    padding: 0 var(--space-2);
    border-bottom: 1px solid var(--border);
  }
  .closed .side-tabs {
    flex-direction: column;
    height: auto;
    padding: var(--space-2) 0;
    border: 0;
  }
  .closed .side-tabs button:not(.collapse) {
    display: none;
  }
  .side-tabs button {
    display: flex;
    align-items: center;
    gap: 6px;
    height: 30px;
    padding: 0 10px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    font-size: var(--text-sm);
    font-weight: 550;
  }
  .side-tabs button:hover {
    background: var(--surface-hover);
    color: var(--text);
  }
  .side-tabs button.active {
    background: var(--surface-3);
    color: var(--text);
  }
  .collapse {
    margin-left: auto;
    width: 32px;
    justify-content: center;
    padding: 0 !important;
  }
  .closed .collapse {
    margin: 0;
  }
  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
  }
  .count {
    padding: 0 6px;
    border-radius: 999px;
    background: var(--accent);
    color: var(--accent-contrast);
    font-size: 10px;
    font-weight: 700;
    line-height: 16px;
  }
  .side-body {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }
  .side-body.pad {
    padding: var(--space-4);
  }

  /* narrow (a tiled desktop window…): no palette, so two columns — a hidden grid item takes
     no column, and the canvas would otherwise land in the palette's empty one */
  @media (max-width: 900px) {
    .editor {
      grid-template-columns: minmax(0, 1fr) var(--side-w, 320px);
    }
    .editor.closed {
      grid-template-columns: minmax(0, 1fr) 52px;
    }
    .editor :global(.palette) {
      display: none;
    }
  }
</style>
