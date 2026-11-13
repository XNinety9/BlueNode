<script lang="ts">
  import { Tween } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import { live } from '../../stores/live.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const min = $derived(Number(config.min ?? 0));
  const max = $derived(Number(config.max ?? 100));
  const unit = $derived(String(config.unit ?? ''));
  const value = $derived(Number(live.values.get(nodeId) ?? min));

  const shown = new Tween(0, { duration: 700, easing: cubicOut });
  $effect(() => {
    shown.target = value;
  });

  // 240° arc, opening at the bottom
  const R = 80;
  const START = 150;
  const SWEEP = 240;
  const ratio = $derived(Math.max(0, Math.min(1, (shown.current - min) / (max - min))));

  function polar(deg: number) {
    const a = (deg * Math.PI) / 180;
    return [100 + R * Math.cos(a), 100 + R * Math.sin(a)];
  }
  function arc(from: number, to: number) {
    const [x1, y1] = polar(from);
    const [x2, y2] = polar(to);
    const large = to - from > 180 ? 1 : 0;
    return `M ${x1} ${y1} A ${R} ${R} 0 ${large} 1 ${x2} ${y2}`;
  }

  const track = arc(START, START + SWEEP);
  const fill = $derived(arc(START, START + Math.max(0.01, ratio * SWEEP)));
  const knob = $derived(polar(START + ratio * SWEEP));
  // colour shifts from cool to warm along the range
  const hue = $derived(210 - ratio * 200);
</script>

<div class="gauge">
  <svg viewBox="0 0 200 175" style="--g: hsl({hue} 72% 55%)">
    <path d={track} class="track" />
    <path d={fill} class="fill" />
    <circle cx={knob[0]} cy={knob[1]} r="7" class="knob" />
    <text x="100" y="104" class="value">{shown.current.toFixed(1)}</text>
    <text x="100" y="128" class="unit">{unit}</text>
    <text x={polar(START)[0] + 4} y="170" class="bound" text-anchor="middle">{min}</text>
    <text x={polar(START + SWEEP)[0] - 4} y="170" class="bound" text-anchor="middle">{max}</text>
  </svg>
</div>

<style>
  .gauge {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 0;
  }
  svg {
    max-width: 100%;
    max-height: 100%;
    overflow: visible;
  }
  path {
    fill: none;
    stroke-width: 14;
    stroke-linecap: round;
  }
  .track {
    stroke: var(--surface-3);
  }
  .fill {
    stroke: var(--g);
    filter: drop-shadow(0 0 6px color-mix(in srgb, var(--g) 45%, transparent));
    transition: stroke 600ms var(--ease);
  }
  .knob {
    fill: var(--surface);
    stroke: var(--g);
    stroke-width: 4;
  }
  text {
    fill: var(--text);
    text-anchor: middle;
    font-family: var(--font-sans);
  }
  .value {
    font-size: 38px;
    font-weight: 700;
    letter-spacing: -0.03em;
    font-variant-numeric: tabular-nums;
  }
  .unit {
    font-size: 14px;
    fill: var(--text-3);
    font-weight: 500;
  }
  .bound {
    font-size: 11px;
    fill: var(--text-3);
  }
</style>
