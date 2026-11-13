<script lang="ts">
  import { live } from '../../stores/live.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const min = $derived(Number(config.min ?? 0));
  const max = $derived(Number(config.max ?? 100));
  const step = $derived(Number(config.step ?? 1));
  const showUnit = $derived(max === 100);

  // Value known by the store (shared across clients).
  const external = $derived.by(() => {
    const n = Number(live.values.get(nodeId));
    return Number.isFinite(n) ? n : min;
  });

  // Local value shown while the user drags.
  let local = $state(0);
  $effect.pre(() => {
    local = external;
  });

  const pct = $derived(
    Math.min(100, Math.max(0, max > min ? ((local - min) / (max - min)) * 100 : 0)),
  );

  function onInput(e: Event) {
    local = Number((e.currentTarget as HTMLInputElement).value);
  }

  function onChange(e: Event) {
    const v = Number((e.currentTarget as HTMLInputElement).value);
    local = v;
    live.widgetInput(nodeId, v);
  }
</script>

<div class="slider-wrap">
  <div class="value">
    <span class="num">{local}</span>{#if showUnit}<span class="unit">%</span>{/if}
  </div>
  <input
    class="slider"
    type="range"
    {min}
    {max}
    {step}
    value={local}
    style:--pct="{pct}%"
    oninput={onInput}
    onchange={onChange}
  />
</div>

<style>
  .slider-wrap {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: var(--space-2);
    padding: 0 var(--space-2);
  }

  .value {
    display: flex;
    align-items: baseline;
    justify-content: center;
    gap: 2px;
    font-size: 28px;
    font-weight: 650;
    line-height: 1.1;
    font-variant-numeric: tabular-nums;
    color: var(--text);
  }

  .unit {
    font-size: var(--text-lg);
    font-weight: 600;
    color: var(--text-2);
  }

  .slider {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 20px;
    margin: 0;
    padding: 0;
    background: transparent;
    cursor: pointer;
    outline: none;
  }

  /* ---- WebKit / Blink ---- */
  .slider::-webkit-slider-runnable-track {
    height: 6px;
    border-radius: 999px;
    background: linear-gradient(
      to right,
      var(--accent) 0%,
      var(--accent) var(--pct),
      var(--surface-3) var(--pct),
      var(--surface-3) 100%
    );
    box-shadow: inset 0 0 0 1px var(--border);
  }

  .slider::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    box-sizing: border-box;
    width: 20px;
    height: 20px;
    margin-top: -7px;
    border-radius: 50%;
    border: 2px solid var(--accent);
    background: var(--accent-contrast);
    box-shadow: var(--shadow-md);
  }

  .slider:focus-visible::-webkit-slider-thumb {
    box-shadow: 0 0 0 4px var(--accent-soft), var(--shadow-md);
  }

  /* ---- Firefox ---- */
  .slider::-moz-range-track {
    height: 6px;
    border-radius: 999px;
    background: linear-gradient(
      to right,
      var(--accent) 0%,
      var(--accent) var(--pct),
      var(--surface-3) var(--pct),
      var(--surface-3) 100%
    );
    box-shadow: inset 0 0 0 1px var(--border);
  }

  .slider::-moz-range-progress {
    background: transparent;
  }

  .slider::-moz-range-thumb {
    box-sizing: border-box;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    border: 2px solid var(--accent);
    background: var(--accent-contrast);
    box-shadow: var(--shadow-md);
  }

  .slider:focus-visible::-moz-range-thumb {
    box-shadow: 0 0 0 4px var(--accent-soft), var(--shadow-md);
  }

</style>
