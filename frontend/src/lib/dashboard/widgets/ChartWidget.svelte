<script lang="ts">
  import { live } from '../../stores/live.svelte';

  let { nodeId }: { nodeId: string; config: Record<string, unknown> } = $props();

  let w = $state(0);
  let h = $state(0);
  let hoverX = $state<number | null>(null);

  const PAD = { l: 34, r: 12, t: 10, b: 20 };
  const data = $derived((live.history.get(nodeId)?.[''] ?? []).map((p) => ({ t: p.t, v: p.v ?? 0 })));

  const scale = $derived.by(() => {
    if (data.length < 2 || w === 0) return null;
    const vs = data.map((d) => d.v);
    let lo = Math.min(...vs);
    let hi = Math.max(...vs);
    const pad = Math.max(0.5, (hi - lo) * 0.2);
    lo = Math.floor(lo - pad);
    hi = Math.ceil(hi + pad);
    const t0 = data[0].t;
    const t1 = data[data.length - 1].t;
    const iw = w - PAD.l - PAD.r;
    const ih = h - PAD.t - PAD.b;
    return {
      lo,
      hi,
      x: (t: number) => PAD.l + ((t - t0) / (t1 - t0 || 1)) * iw,
      y: (v: number) => PAD.t + (1 - (v - lo) / (hi - lo)) * ih,
    };
  });

  // smooth curve: monotone cubic interpolation (no overshoot, no "steps")
  const line = $derived.by(() => {
    if (!scale) return '';
    const p = data.map((d) => [scale.x(d.t), scale.y(d.v)]);
    const n = p.length;
    const slope = (i: number) => (p[i + 1][1] - p[i][1]) / (p[i + 1][0] - p[i][0] || 1);
    const m: number[] = new Array(n);
    m[0] = slope(0);
    m[n - 1] = slope(n - 2);
    for (let i = 1; i < n - 1; i++) {
      const a = slope(i - 1);
      const b = slope(i);
      m[i] = a * b <= 0 ? 0 : (2 * a * b) / (a + b);
    }
    let d = `M ${p[0][0]} ${p[0][1]}`;
    for (let i = 0; i < n - 1; i++) {
      const dx = (p[i + 1][0] - p[i][0]) / 3;
      d += ` C ${p[i][0] + dx} ${p[i][1] + m[i] * dx}, ${p[i + 1][0] - dx} ${p[i + 1][1] - m[i + 1] * dx}, ${p[i + 1][0]} ${p[i + 1][1]}`;
    }
    return d;
  });
  const area = $derived(
    scale && line ? `${line} L ${scale.x(data[data.length - 1].t)} ${h - PAD.b} L ${PAD.l} ${h - PAD.b} Z` : '',
  );
  const ticks = $derived(scale ? [scale.lo, (scale.lo + scale.hi) / 2, scale.hi] : []);
  const last = $derived(data[data.length - 1]);

  const hovered = $derived.by(() => {
    if (hoverX === null || !scale) return null;
    let best = data[0];
    for (const d of data) if (Math.abs(scale.x(d.t) - hoverX) < Math.abs(scale.x(best.t) - hoverX)) best = d;
    return best;
  });

  function onpointermove(e: PointerEvent) {
    const r = (e.currentTarget as SVGElement).getBoundingClientRect();
    hoverX = e.clientX - r.left;
  }
  const fmtTime = (t: number) => new Date(t).toLocaleTimeString('en-GB', { hour12: false });
</script>

<div class="chart" bind:clientWidth={w} bind:clientHeight={h}>
  {#if scale}
    <svg width={w} height={h} {onpointermove} onpointerleave={() => (hoverX = null)} role="img" aria-label="Chart">
      <defs>
        <linearGradient id="fill-{nodeId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="var(--accent)" stop-opacity="0.28" />
          <stop offset="1" stop-color="var(--accent)" stop-opacity="0" />
        </linearGradient>
      </defs>
      {#each ticks as t}
        <line x1={PAD.l} x2={w - PAD.r} y1={scale.y(t)} y2={scale.y(t)} class="grid" />
        <text x={PAD.l - 8} y={scale.y(t) + 4} class="tick" text-anchor="end">{t.toFixed(t % 1 ? 1 : 0)}</text>
      {/each}
      <text x={PAD.l} y={h - 4} class="tick">{fmtTime(data[0].t)}</text>
      <text x={w - PAD.r} y={h - 4} class="tick" text-anchor="end">now</text>

      <path d={area} fill="url(#fill-{nodeId})" />
      <path d={line} class="line" />
      <circle cx={scale.x(last.t)} cy={scale.y(last.v)} r="7" class="halo" />
      <circle cx={scale.x(last.t)} cy={scale.y(last.v)} r="3.5" class="pt" />

      {#if hovered}
        {@const hx = scale.x(hovered.t)}
        {@const hy = scale.y(hovered.v)}
        <line x1={hx} x2={hx} y1={PAD.t} y2={h - PAD.b} class="cross" />
        <circle cx={hx} cy={hy} r="4" class="pt" />
        <g transform="translate({Math.min(hx + 10, w - 92)}, {Math.max(hy - 34, 4)})">
          <rect width="82" height="30" rx="7" class="tip" />
          <text x="9" y="13" class="tip-v">{hovered.v.toFixed(1)}</text>
          <text x="9" y="25" class="tip-t">{fmtTime(hovered.t)}</text>
        </g>
      {/if}
    </svg>
  {/if}
</div>

<style>
  .chart {
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  svg {
    display: block;
    cursor: crosshair;
  }
  .grid {
    stroke: var(--border);
    stroke-dasharray: 3 4;
  }
  .tick {
    fill: var(--text-3);
    font-size: 10.5px;
    font-family: var(--font-sans);
    font-variant-numeric: tabular-nums;
  }
  .line {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2.2;
    stroke-linejoin: round;
  }
  .pt {
    fill: var(--accent);
    stroke: var(--surface);
    stroke-width: 2;
  }
  .halo {
    fill: var(--accent);
    opacity: 0.2;
    animation: pulse 2s infinite;
    transform-box: fill-box;
    transform-origin: center;
  }
  @keyframes pulse {
    50% {
      scale: 1.6;
      opacity: 0.05;
    }
  }
  .cross {
    stroke: var(--border-strong);
  }
  .tip {
    fill: var(--surface);
    stroke: var(--border);
    filter: drop-shadow(0 4px 10px rgba(0, 0, 0, 0.15));
  }
  .tip-v {
    fill: var(--text);
    font-size: 12px;
    font-weight: 650;
  }
  .tip-t {
    fill: var(--text-3);
    font-size: 10px;
  }
</style>
