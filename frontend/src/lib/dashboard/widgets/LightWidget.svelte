<script lang="ts">
  import { live } from '../../stores/live.svelte';
  import { bodyText, lightColor } from './lightColor';

  // Value sent by the ui-light node: { color: CSS color | null (off), label }
  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const value = $derived(live.values.get(nodeId) as { color?: string | null; label?: string } | undefined);
  const color = $derived(lightColor(value?.color));
  const on = $derived(color !== null);
  // the label of the value (undefined before any value arrived) and the Label setting, which the card header shows
  const valueLabel = $derived(value ? (value.label ?? '') : undefined);
  const configLabel = $derived(typeof config.label === 'string' ? config.label : undefined);
  const body = $derived(bodyText(valueLabel, configLabel));
  // a new value (not a repeated one) restarts the pulse
  const pulseKey = $derived(JSON.stringify(value ?? null));
</script>

<div class="light-wrap">
  {#key pulseKey}
    <span
      class="dot"
      class:on
      style:--dot={on ? color : 'var(--text-3)'}
      aria-hidden="true"
    ></span>
  {/key}
  {#if body !== null}
    <span class="light-text" title={body}>{body}</span>
  {/if}
</div>

<style>
  .light-wrap {
    width: 100%;
    height: 100%;
    min-width: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: var(--space-2);
    padding: 0 var(--space-3);
    container-type: size;
  }

  .dot {
    flex: none;
    width: clamp(16px, 42cqmin, 96px);
    height: clamp(16px, 42cqmin, 96px);
    border-radius: 50%;
    background: var(--dot);
    border: 1px solid var(--border-strong);
    animation: pulse 600ms var(--ease);
  }

  .dot.on {
    box-shadow:
      0 0 0 2px color-mix(in srgb, var(--dot) 25%, transparent),
      0 0 18px 4px color-mix(in srgb, var(--dot) 45%, transparent);
  }

  /* not `.label`: app.css has a global .label (uppercase captions) */
  .light-text {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    max-width: 100%;
    min-width: 0;
    overflow: hidden;
    overflow-wrap: anywhere;
    text-align: center;
    font-size: clamp(12px, 11cqi, 20px);
    font-weight: 600;
    line-height: 1.25;
    color: var(--text);
  }

  @keyframes pulse {
    0% {
      transform: scale(0.8);
      opacity: 0.6;
    }
    60% {
      transform: scale(1.06);
    }
    100% {
      transform: scale(1);
      opacity: 1;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .dot {
      animation: none;
    }
  }
</style>
