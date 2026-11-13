<script lang="ts">
  import { live } from '../../stores/live.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const HEX = /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i;

  const label = $derived(String(config.label ?? ''));
  const bg = $derived(
    typeof config.color === 'string' && HEX.test(config.color) ? config.color : 'var(--accent)',
  );

  interface Ripple {
    id: number;
    x: number;
    y: number;
  }
  let ripples = $state<Ripple[]>([]);
  let seq = 0;

  function press(e: MouseEvent) {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    const id = ++seq;
    ripples = [...ripples, { id, x: e.clientX - rect.left, y: e.clientY - rect.top }];
    setTimeout(() => {
      ripples = ripples.filter((r) => r.id !== id);
    }, 600);
    live.widgetInput(nodeId, true);
  }
</script>

<div class="button-wrap">
  <button type="button" class="btn" style:--btn-bg={bg} onclick={press}>
    <span class="btn-text">{label}</span>
    {#each ripples as r (r.id)}
      <span class="ripple" style:left="{r.x}px" style:top="{r.y}px"></span>
    {/each}
  </button>
</div>

<style>
  .button-wrap {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .btn {
    position: relative;
    overflow: hidden;
    width: 100%;
    height: 100%;
    max-height: 72px;
    min-height: 34px;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 var(--space-4);
    border: 0;
    border-radius: 999px;
    background: var(--btn-bg, var(--accent));
    color: var(--accent-contrast);
    box-shadow:
      0 6px 16px -6px color-mix(in srgb, var(--btn-bg, var(--accent)) 75%, transparent),
      var(--shadow-sm);
    transition:
      transform var(--dur-fast) var(--ease),
      filter var(--dur) var(--ease),
      box-shadow var(--dur) var(--ease);
    -webkit-tap-highlight-color: transparent;
  }

  .btn:hover {
    filter: brightness(1.06);
    box-shadow:
      0 10px 22px -8px color-mix(in srgb, var(--btn-bg, var(--accent)) 85%, transparent),
      var(--shadow-sm);
  }

  .btn:active {
    transform: scale(0.97);
  }

  .btn:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 3px;
  }

  .btn-text {
    display: block;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: var(--text-lg);
    font-weight: 600;
    letter-spacing: 0.01em;
    pointer-events: none;
  }

  .ripple {
    position: absolute;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--accent-contrast);
    opacity: 0.45;
    transform: translate(-50%, -50%) scale(0);
    pointer-events: none;
    animation: ripple 600ms var(--ease) forwards;
  }

  @keyframes ripple {
    to {
      transform: translate(-50%, -50%) scale(60);
      opacity: 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .btn,
    .ripple {
      transition: none;
      animation: none;
    }
    .ripple {
      display: none;
    }
  }
</style>
