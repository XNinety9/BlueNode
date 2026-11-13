<script lang="ts">
  import { live } from '../../stores/live.svelte';

  let { nodeId, config }: { nodeId: string; config: Record<string, unknown> } = $props();

  const value = $derived(Boolean(live.values.get(nodeId)));
  const ariaLabel = $derived(String(config.label ?? 'Switch'));

  function toggle() {
    live.widgetInput(nodeId, !value);
  }
</script>

<div class="switch-wrap">
  <button
    type="button"
    role="switch"
    aria-checked={value}
    aria-label={ariaLabel}
    class="track"
    class:on={value}
    onclick={toggle}
  >
    <span class="knob"></span>
  </button>
  <span class="state">{value ? 'On' : 'Off'}</span>
</div>

<style>
  .switch-wrap {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: var(--space-3);
    padding: var(--space-2);
  }

  .track {
    position: relative;
    flex: none;
    width: 64px;
    height: 36px;
    padding: 0;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    background: var(--surface-3);
    transition:
      background var(--dur) var(--ease),
      border-color var(--dur) var(--ease),
      box-shadow var(--dur) var(--ease);
    -webkit-tap-highlight-color: transparent;
  }

  .track.on {
    background: var(--accent);
    border-color: var(--accent);
  }

  .track:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 3px;
  }

  .knob {
    position: absolute;
    top: 2px;
    left: 2px;
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: var(--accent-contrast);
    box-shadow: var(--shadow-md);
    transition:
      transform var(--dur) var(--ease),
      width var(--dur-fast) var(--ease);
  }

  .track.on .knob {
    transform: translateX(28px);
  }

  .state {
    font-size: var(--text-lg);
    font-weight: 600;
    color: var(--text-2);
    user-select: none;
  }

  @media (prefers-reduced-motion: reduce) {
    .track,
    .knob {
      transition: none;
    }
  }
</style>
