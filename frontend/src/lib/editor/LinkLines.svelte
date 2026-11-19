<script lang="ts">
  // The dashed lines from a link out (or link call) to the link ins of its channel, drawn in flow
  // coordinates behind the nodes. They are not edges: nothing can be wired or selected on them.
  import { ViewportPortal, getBezierPath, Position } from '@xyflow/svelte';
  import { SvelteSet } from 'svelte/reactivity';
  import { untrack } from 'svelte';
  import { flows } from '../stores/flows.svelte';
  import { live } from '../stores/live.svelte';
  import { links } from './linkstate.svelte';

  const FLASH_MS = 400;
  const lines = $derived(links.map.lines[flows.active.id] ?? []);
  const byId = $derived(new Map(flows.active.nodes.map((n) => [n.id, n])));

  const geoms = $derived(
    lines.flatMap((line) => {
      const from = byId.get(line.from);
      const to = byId.get(line.to);
      if (!from || !to) return [];
      const [d] = getBezierPath({
        sourceX: from.position.x + (from.measured?.width ?? 170),
        sourceY: from.position.y + (from.measured?.height ?? 48) / 2,
        targetX: to.position.x,
        targetY: to.position.y + (to.measured?.height ?? 48) / 2,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      });
      return [{ id: line.id, d }];
    }),
  );

  // a line flashes when a message goes through it (live.pulses holds the time of each one)
  const flashing = new SvelteSet<string>();
  const seen = new Map<string, number>();
  $effect(() => {
    for (const line of lines) {
      const ts = live.pulses.get(line.id);
      if (!ts || seen.get(line.id) === ts) continue;
      seen.set(line.id, ts);
      untrack(() => flashing.add(line.id));
      setTimeout(() => flashing.delete(line.id), FLASH_MS);
    }
  });
</script>

<ViewportPortal target="back">
  <svg class="links" aria-hidden="true">
    {#each geoms as g (g.id)}
      <path d={g.d} class:flash={flashing.has(g.id)} />
    {/each}
  </svg>
</ViewportPortal>

<style>
  .links {
    position: absolute;
    left: 0;
    top: 0;
    width: 1px;
    height: 1px;
    overflow: visible;
    pointer-events: none;
  }
  .links path {
    fill: none;
    stroke: var(--border-strong);
    stroke-width: 1.5;
    stroke-dasharray: 6 4;
    transition: stroke 300ms var(--ease);
  }
  .links path.flash {
    stroke: var(--accent);
    stroke-width: 2;
  }
</style>
