<script lang="ts">
  // Renders node help. The markdown comes from node classes — including plugins and project
  // nodes, i.e. third-party content — so the HTML is always sanitized.
  let { source }: { source: string } = $props();

  let renderer = $state<((md: string) => string) | null>(null);
  import('./render').then((m) => (renderer = m.render));

  const html = $derived(renderer ? renderer(source) : '');
</script>

<div class="md">{@html html}</div>

<style>
  .md {
    font-size: var(--text-sm);
    line-height: 1.6;
    color: var(--text);
    overflow-wrap: anywhere;
  }
  .md :global(p) {
    margin: 0 0 var(--space-3);
  }
  .md :global(p:first-child) {
    font-size: var(--text-md);
    font-weight: 500;
  }
  .md :global(h3),
  .md :global(h4) {
    margin: var(--space-5) 0 var(--space-2);
    padding-bottom: 4px;
    border-bottom: 1px solid var(--border);
    font-size: var(--text-xs);
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .md :global(ul),
  .md :global(ol) {
    margin: 0 0 var(--space-3);
    padding-left: 20px;
  }
  .md :global(li) {
    margin: 3px 0;
  }
  .md :global(li::marker) {
    color: var(--text-3);
  }
  .md :global(strong) {
    font-weight: 650;
  }
  .md :global(code) {
    padding: 1px 5px;
    border-radius: 4px;
    background: var(--surface-3);
    font-family: var(--font-mono);
    font-size: 11.5px;
  }
  .md :global(pre) {
    margin: 0 0 var(--space-3);
    padding: 10px 12px;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--surface-2);
    overflow-x: auto;
  }
  .md :global(pre code) {
    padding: 0;
    background: none;
    font-size: 11.5px;
    line-height: 1.55;
  }
  .md :global(a) {
    color: var(--accent);
  }
  .md :global(table) {
    border-collapse: collapse;
    margin: 0 0 var(--space-3);
    font-size: 12px;
  }
  .md :global(th),
  .md :global(td) {
    padding: 4px 8px;
    border: 1px solid var(--border);
    text-align: left;
  }
  .md :global(blockquote) {
    margin: 0 0 var(--space-3);
    padding: 4px 12px;
    border-left: 3px solid var(--accent);
    color: var(--text-2);
  }
</style>
