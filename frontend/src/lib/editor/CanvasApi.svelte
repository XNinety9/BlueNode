<script lang="ts" module>
  import { useSvelteFlow } from '@xyflow/svelte';

  export type FlowApi = ReturnType<typeof useSvelteFlow>;
</script>

<script lang="ts">
  /*
   * Hands the editor the helpers of the <SvelteFlow> it is rendered in (screen ↔ flow positions,
   * zoom, fit view, center). They must come from inside: there, Svelte Flow gives children the
   * store of their own instance. Taken from outside, through the provider, they went stale — the
   * canvas is re-created on each tab change, and the destroyed instance leaves an empty store in
   * the provider (drops landed far from the mouse, zoom buttons did nothing).
   */
  import { onMount } from 'svelte';

  let { register, unregister }: { register: (api: FlowApi) => void; unregister: (api: FlowApi) => void } = $props();

  const api = useSvelteFlow();
  onMount(() => {
    register(api);
    return () => unregister(api);
  });
</script>
