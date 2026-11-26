<script lang="ts">
  // The one chart widget: every kind of the Chart node, drawn by ECharts from chartOption().
  import { onDestroy } from 'svelte';
  import type { ECharts } from 'echarts/core';
  import { live } from '../../stores/live.svelte';
  import { ui } from '../../stores/ui.svelte';
  import { chartOption } from '../charts/option';
  import { readTheme } from '../charts/theme';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  let el = $state<HTMLDivElement>();
  let chart = $state<ECharts | null>(null);
  let w = $state(0);
  let h = $state(0);

  const option = $derived.by(() => {
    void ui.theme; // the CSS variables change with it
    return chartOption(
      {
        kind: typeof config.kind === 'string' ? config.kind : 'area',
        config,
        history: live.history.get(nodeId),
        value: live.values.get(nodeId) as { shape: string; data?: Record<string, unknown> } | undefined,
      },
      readTheme(el ?? document.documentElement),
    );
  });

  $effect(() => {
    if (!el || chart) return;
    const target = el;
    import('../charts/echarts').then(({ default: echarts }) => {
      if (target.isConnected) chart = echarts.init(target, null, { renderer: 'svg' });
    });
  });

  let failed = $state(false);

  $effect(() => {
    if (!chart) return;
    failed = false;
    try {
      if (option) chart.setOption(option, { notMerge: true });
      else chart.clear();
    } catch (e) {
      // data ECharts cannot draw: an empty chart, never a broken dashboard
      console.warn('chart not drawn:', e);
      failed = true;
      chart.clear();
    }
  });

  $effect(() => {
    void w;
    void h;
    chart?.resize();
  });

  onDestroy(() => chart?.dispose());
</script>

<div class="chart" bind:clientWidth={w} bind:clientHeight={h}>
  <div class="canvas" bind:this={el}></div>
  {#if !option}
    <div class="empty">No data yet</div>
  {:else if failed}
    <div class="empty">This data cannot be drawn</div>
  {:else if !chart}
    <div class="empty"><span class="spinner"></span></div>
  {/if}
</div>

<style>
  .chart {
    position: relative;
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  .canvas {
    position: absolute;
    inset: 0;
  }
  .empty {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--text-3);
    font-size: 12px;
    pointer-events: none;
  }
  .spinner {
    width: 16px;
    height: 16px;
    border-radius: 50%;
    border: 2px solid var(--border);
    border-top-color: var(--accent);
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin {
    to {
      rotate: 360deg;
    }
  }
</style>
