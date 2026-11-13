<script lang="ts">
  import { onMount } from 'svelte';
  import { ui } from '../stores/ui.svelte';
  import { loadMonaco } from './monaco';
  import type * as Monaco from 'monaco-editor';

  interface Marker {
    line: number;
    column?: number | null;
    message: string;
    severity?: 'error' | 'warning';
  }

  let {
    value,
    onchange,
    height = 280,
    markers = [],
    onsave,
    reveal,
  }: {
    value: string;
    onchange: (v: string) => void;
    /** px, or a CSS size such as '100%' */
    height?: number | string;
    markers?: Marker[];
    onsave?: () => void;
    /** set to { line, n } (change n each time) to jump to a line */
    reveal?: { line: number; n: number } | null;
  } = $props();

  let host: HTMLDivElement;
  let editor: Monaco.editor.IStandaloneCodeEditor | undefined;
  let monaco = $state.raw<typeof Monaco>();
  let ready = $state(false);

  const theme = $derived(ui.theme === 'dark' ? 'bn-dark' : 'bn-light');

  onMount(() => {
    let disposed = false;
    loadMonaco().then((m) => {
      if (disposed) return;
      monaco = m;
      editor = m.editor.create(host, {
        value,
        language: 'python',
        theme,
        fontFamily: "'JetBrains Mono Variable', monospace",
        fontSize: 12.5,
        lineHeight: 20,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        automaticLayout: true,
        padding: { top: 10, bottom: 10 },
        renderLineHighlight: 'line',
        tabSize: 4,
        lineNumbersMinChars: 3,
        overviewRulerLanes: 0,
        scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
      });
      editor.onDidChangeModelContent(() => onchange(editor!.getValue()));
      editor.addCommand(m.KeyMod.CtrlCmd | m.KeyCode.KeyS, () => onsave?.());
      ready = true;
    });
    return () => {
      disposed = true;
      editor?.dispose();
    };
  });

  $effect(() => {
    monaco?.editor.setTheme(theme);
  });

  // external value changes (e.g. revert) — a no-op while the user types, since values match
  $effect(() => {
    if (ready && editor && value !== editor.getValue()) editor.setValue(value);
  });

  $effect(() => {
    const model = ready ? editor?.getModel() : null;
    if (!monaco || !model) return;
    const m = monaco;
    m.editor.setModelMarkers(
      model,
      'bluenode',
      markers.map((mk) => {
        const line = Math.min(Math.max(mk.line, 1), model.getLineCount());
        return {
          startLineNumber: line,
          endLineNumber: line,
          startColumn: mk.column ?? 1,
          endColumn: mk.column ? mk.column + 1 : model.getLineMaxColumn(line),
          message: mk.message,
          severity: mk.severity === 'warning' ? m.MarkerSeverity.Warning : m.MarkerSeverity.Error,
        };
      }),
    );
  });

  $effect(() => {
    if (!reveal || !ready || !editor) return;
    editor.revealLineInCenter(reveal.line);
    editor.setPosition({ lineNumber: reveal.line, column: 1 });
    editor.focus();
  });
</script>

<div class="code" style="height: {typeof height === 'number' ? `${height}px` : height}">
  <div class="host" bind:this={host}></div>
  {#if !ready}
    <!-- Read-only preview while Monaco loads: same font & metrics, so no blank frame. -->
    <pre class="fallback">{#each value.split('\n') as line, i}<span class="ln">{i + 1}</span>{line}
{/each}</pre>
  {/if}
</div>

<style>
  .code {
    position: relative;
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    overflow: hidden;
    background: var(--surface-2);
  }
  :global([data-theme='dark']) .code {
    background: #10141e;
  }
  .host {
    position: absolute;
    inset: 0;
  }
  .fallback {
    position: absolute;
    inset: 0;
    margin: 0;
    padding: 10px 12px 10px 0;
    overflow: hidden;
    font-family: var(--font-mono);
    font-size: 12.5px;
    line-height: 20px;
    color: var(--text-2);
    white-space: pre;
  }
  .ln {
    display: inline-block;
    width: 44px;
    padding-right: 18px;
    text-align: right;
    color: var(--text-3);
    opacity: 0.6;
  }
</style>
