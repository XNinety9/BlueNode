<script lang="ts">
  import {
    Play,
    Plus,
    Trash2,
    Mail,
    Timer,
    MousePointerClick,
    CircleAlert,
    CircleCheck,
    CircleX,
    Save,
    FlaskConical,
    LoaderCircle,
    Upload,
  } from '@lucide/svelte';
  import { studio, outcome, type RunEvent } from '../stores/studio.svelte';
  import JsonTree from '../editor/JsonTree.svelte';

  let tab = $state<'results' | 'logs' | 'cases'>('results');
  let caseName = $state<string | null>(null);

  const events = $derived(studio.result?.events ?? []);
  const outputs = $derived(studio.result ? outcome(studio.result).outputs.length : 0);
  const errorCount = $derived(studio.result ? outcome(studio.result).errors.length : 0);
  const caseStats = $derived.by(() => {
    const r = Object.values(studio.caseResults);
    return { passed: r.filter((x) => x.passed).length, failed: r.filter((x) => !x.passed).length };
  });

  function onkeydown(e: KeyboardEvent) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      studio.run();
      tab = 'results';
    }
  }

  function stepIcon(kind: string) {
    return kind === 'wait' ? Timer : kind === 'widget' ? MousePointerClick : Mail;
  }

  const portLabel = (i: number) => studio.node?.outputLabels?.[i] ?? `out ${i + 1}`;

  function errorOf(e: RunEvent) {
    return e as Extract<RunEvent, { kind: 'error' }>;
  }
</script>

<svelte:window {onkeydown} />

<section class="bench">
  <!-- steps -->
  <div class="steps">
    <div class="bar">
      <span class="label">Test bench</span>
      <button class="btn btn-primary run" onclick={() => ((tab = 'results'), studio.run())} disabled={studio.running || !studio.current} title="Run (Ctrl+Enter)">
        {#if studio.running}<LoaderCircle size={14} class="spin" />{:else}<Play size={14} fill="currentColor" />{/if}
        Run
      </button>
    </div>
    <div class="step-list">
      {#each studio.steps as step, i}
        {@const Icon = stepIcon(step.kind)}
        <div class="step">
          <div class="step-head">
            <span class="n">{i + 1}</span>
            <Icon size={13} />
            <span class="kind">{step.kind === 'input' ? 'Message' : step.kind === 'wait' ? 'Wait' : 'Widget value'}</span>
            <button class="rm" onclick={() => studio.removeStep(i)} aria-label="Remove step"><Trash2 size={12} /></button>
          </div>
          {#if step.kind === 'wait'}
            <label class="wait">
              <input class="input mono" type="number" min="0" step="0.1" bind:value={step.seconds} /> seconds
            </label>
          {:else}
            <textarea class="input mono" rows={step.kind === 'input' ? 3 : 1} bind:value={step.text} spellcheck="false"></textarea>
          {/if}
        </div>
      {/each}
      {#if studio.stepError}<p class="step-error">{studio.stepError}</p>{/if}
      <div class="add">
        <button onclick={() => studio.addStep('input')}><Plus size={12} /> Message</button>
        <button onclick={() => studio.addStep('wait')}><Plus size={12} /> Wait</button>
        {#if studio.node?.widget}<button onclick={() => studio.addStep('widget')}><Plus size={12} /> Widget</button>{/if}
      </div>
    </div>
  </div>

  <!-- results -->
  <div class="results">
    <div class="bar tabs">
      <button class:on={tab === 'results'} onclick={() => (tab = 'results')}>
        Results
        {#if studio.result}<span class="pill">{outputs} out</span>{#if errorCount}<span class="pill bad">{errorCount} err</span>{/if}{/if}
      </button>
      <button class:on={tab === 'logs'} onclick={() => (tab = 'logs')}>
        Logs {#if studio.result?.logs.length}<span class="pill">{studio.result.logs.length}</span>{/if}
      </button>
      <button class:on={tab === 'cases'} onclick={() => (tab = 'cases')}>
        <FlaskConical size={13} /> Test cases <span class="pill">{studio.cases.length}</span>
        {#if caseStats.failed}<span class="pill bad">{caseStats.failed} failed</span>{/if}
      </button>
      <span class="spacer"></span>
      {#if tab === 'results' && studio.result && !studio.result.timeout}
        {#if caseName === null}
          <button class="action" onclick={() => (caseName = '')} title="Keep this result as an expected outcome">
            <Save size={13} /> Save as test case
          </button>
        {:else}
          <!-- svelte-ignore a11y_autofocus -->
          <input
            class="input case-name"
            placeholder="Test case name"
            autofocus
            bind:value={caseName}
            onkeydown={(e) => {
              if (e.key === 'Enter') {
                studio.saveCase(caseName ?? '');
                caseName = null;
              } else if (e.key === 'Escape') caseName = null;
            }}
            onblur={() => (caseName = null)}
          />
        {/if}
      {:else if tab === 'cases' && studio.cases.length}
        <button class="action" onclick={() => studio.runCases()} disabled={studio.running}><Play size={12} /> Run all</button>
      {/if}
    </div>

    <div class="pane">
      {#if tab === 'results'}
        {#if !studio.result}
          <p class="hint">Add steps on the left, then <b>Run</b> (Ctrl+Enter). The node runs in a separate process: an infinite loop can't hurt your flows.</p>
        {:else}
          {#if studio.result.problems?.length}
            {#each studio.result.problems as p}
              <div class="ev error">
                <CircleAlert size={13} />
                <button class="msg" onclick={() => studio.goto(p.line)}>{p.message}</button>
                {#if p.line}<span class="ln">line {p.line}</span>{/if}
              </div>
            {/each}
          {/if}
          {#each events as e}
            {#if e.kind === 'step'}
              <div class="ev step-mark"><span>step {e.index + 1}</span><i></i><span class="t">{e.t} ms</span></div>
            {:else if e.kind === 'output'}
              <div class="ev output">
                <span class="port">{portLabel(e.output)}</span>
                <div class="tree"><JsonTree value={e.msg} /></div>
                <span class="t">{e.t} ms</span>
              </div>
            {:else if e.kind === 'status'}
              <div class="ev status">
                <span class="dot {e.status?.color ?? 'none'}"></span>
                <span>{e.status ? `status: ${e.status.text}` : 'status cleared'}</span>
                <span class="t">{e.t} ms</span>
              </div>
            {:else if e.kind === 'error'}
              {@const err = errorOf(e)}
              <details class="ev error">
                <summary>
                  <CircleAlert size={13} />
                  <span class="msg">{err.message}</span>
                  {#if err.line}<button class="ln" onclick={() => studio.goto(err.line)}>line {err.line}</button>{/if}
                  <span class="t">{e.t} ms</span>
                </summary>
                <pre>{err.traceback}</pre>
              </details>
            {:else if e.kind === 'widget'}
              <div class="ev status"><span>widget ← {JSON.stringify(e.value)}</span><span class="t">{e.t} ms</span></div>
            {:else if e.kind === 'point'}
              <div class="ev status"><span>chart ← {e.value}</span><span class="t">{e.t} ms</span></div>
            {:else if e.kind === 'toast'}
              <div class="ev status"><span>toast ({e.level}): {e.text}</span><span class="t">{e.t} ms</span></div>
            {/if}
          {/each}
          {#if studio.result.duration_ms !== undefined}
            <p class="done">Finished in {studio.result.duration_ms} ms</p>
          {/if}
        {/if}
      {:else if tab === 'logs'}
        {#each studio.result?.logs ?? [] as l}
          <div class="log {l.level}"><span class="t">{l.t} ms</span><span class="lvl">{l.level}</span><pre>{l.text}</pre></div>
        {:else}
          <p class="hint">Messages from <code>self.log.info(…)</code> and <code>print()</code> appear here.</p>
        {/each}
      {:else}
        {#each studio.cases as c (c.name)}
          {@const r = studio.caseResults[c.name]}
          <div class="case" class:passed={r?.passed} class:failed={r && !r.passed}>
            <span class="badge">
              {#if !r}<FlaskConical size={14} />{:else if r.passed}<CircleCheck size={14} />{:else}<CircleX size={14} />{/if}
            </span>
            <span class="cname">{c.name}</span>
            <span class="sub">{c.steps.length} step{c.steps.length > 1 ? 's' : ''} · {c.expect.outputs.length} output{c.expect.outputs.length === 1 ? '' : 's'}{c.expect.errors.length ? ` · ${c.expect.errors.length} error` : ''}</span>
            <button title="Load into the bench" onclick={() => studio.loadCase(c)}><Upload size={13} /></button>
            <button title="Delete" onclick={() => studio.deleteCase(c.name)}><Trash2 size={13} /></button>
          </div>
          {#if r && !r.passed}
            <div class="diff">
              <div><span class="label">Expected</span><JsonTree value={r.expected} /></div>
              <div><span class="label">Got</span><JsonTree value={r.actual} /></div>
            </div>
          {/if}
        {:else}
          <p class="hint">
            Run the bench, check the result, then <b>Save as test case</b>. Cases are stored in
            <code>nodes/{studio.current ?? 'node'}.tests.yaml</code> and a pytest file is generated in <code>nodes/tests/</code>.
          </p>
        {/each}
      {/if}
    </div>
  </div>
</section>

<style>
  .bench {
    display: grid;
    grid-template-columns: minmax(260px, 34%) 1fr;
    min-height: 0;
    border-top: 1px solid var(--border);
    background: var(--surface);
  }
  .bar {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    height: 40px;
    padding: 0 var(--space-3);
    border-bottom: 1px solid var(--border);
  }
  .bar .label {
    flex: 1;
  }
  .run {
    height: 28px;
  }
  .run:disabled,
  .action:disabled {
    opacity: 0.5;
  }
  :global(.spin) {
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin {
    to {
      rotate: 360deg;
    }
  }

  .steps {
    display: flex;
    flex-direction: column;
    min-height: 0;
    border-right: 1px solid var(--border);
  }
  .step-list {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-2) var(--space-3);
  }
  .step {
    margin-bottom: var(--space-2);
    padding: 6px 8px 8px;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--surface-2);
  }
  .step-head {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 5px;
    color: var(--text-2);
    font-size: var(--text-xs);
    font-weight: 600;
  }
  .n {
    display: grid;
    place-items: center;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--surface-3);
    font-size: 10px;
  }
  .kind {
    flex: 1;
  }
  .rm {
    display: flex;
    padding: 2px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: var(--text-3);
  }
  .rm:hover {
    color: var(--danger);
  }
  textarea.input {
    height: auto;
    padding: 6px 8px;
    resize: vertical;
    font-size: 12px;
    line-height: 1.45;
  }
  .wait {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: var(--text-sm);
    color: var(--text-2);
  }
  .wait .input {
    width: 90px;
    height: 28px;
  }
  .step-error {
    margin: 0 0 var(--space-2);
    color: var(--danger);
    font-size: var(--text-sm);
  }
  .add {
    display: flex;
    gap: 4px;
  }
  .add button {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    height: 26px;
    padding: 0 8px;
    border: 1px dashed var(--border-strong);
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    font-size: var(--text-xs);
  }
  .add button:hover {
    border-color: var(--accent);
    color: var(--accent);
  }

  .results {
    display: flex;
    flex-direction: column;
    min-height: 0;
    min-width: 0;
  }
  .tabs {
    gap: 2px;
  }
  .tabs > button:not(.action) {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 28px;
    padding: 0 10px;
    border: 0;
    border-radius: var(--radius-sm);
    background: none;
    color: var(--text-2);
    font-size: var(--text-sm);
    font-weight: 550;
  }
  .tabs > button.on {
    background: var(--surface-3);
    color: var(--text);
  }
  .pill {
    padding: 0 6px;
    border-radius: 999px;
    background: var(--surface-3);
    color: var(--text-2);
    font-size: 10.5px;
    font-weight: 600;
  }
  .tabs > button.on .pill {
    background: var(--surface);
  }
  .pill.bad {
    background: color-mix(in srgb, var(--danger) 15%, transparent);
    color: var(--danger);
  }
  .spacer {
    flex: 1;
  }
  .action {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 28px;
    padding: 0 10px;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--surface);
    font-size: var(--text-xs);
    font-weight: 600;
  }
  .action:hover {
    border-color: var(--accent);
    color: var(--accent);
  }
  .case-name {
    width: 220px;
    height: 28px;
  }

  .pane {
    flex: 1;
    overflow-y: auto;
    padding: var(--space-2) var(--space-3);
  }
  .hint {
    color: var(--text-3);
    font-size: var(--text-sm);
  }
  code {
    font-family: var(--font-mono);
    font-size: 11.5px;
  }
  .ev {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 5px 0;
    font-size: var(--text-sm);
  }
  .t {
    margin-left: auto;
    flex: none;
    color: var(--text-3);
    font-family: var(--font-mono);
    font-size: 10.5px;
  }
  .step-mark {
    align-items: center;
    color: var(--text-3);
    font-size: var(--text-xs);
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }
  .step-mark i {
    flex: 1;
    height: 1px;
    background: var(--border);
  }
  .step-mark .t {
    margin-left: 0;
    text-transform: none;
    letter-spacing: 0;
    font-weight: 400;
  }
  .output .port {
    flex: none;
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--accent-soft);
    color: var(--accent);
    font-size: 10.5px;
    font-weight: 700;
  }
  .tree {
    min-width: 0;
    flex: 1;
  }
  .status {
    align-items: center;
    color: var(--text-2);
  }
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--text-3);
  }
  .dot.green {
    background: var(--ok);
  }
  .dot.blue {
    background: var(--accent);
  }
  .dot.yellow {
    background: var(--warn);
  }
  .dot.red {
    background: var(--danger);
  }
  .dot.none {
    background: none;
    border: 1px dashed var(--border-strong);
  }
  .error {
    color: var(--danger);
  }
  details.ev {
    display: block;
  }
  summary {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    list-style: none;
  }
  .msg {
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
  }
  .ln {
    flex: none;
    padding: 0 6px;
    border: 1px solid currentColor;
    border-radius: 4px;
    background: none;
    color: inherit;
    font-family: var(--font-mono);
    font-size: 10.5px;
  }
  details pre,
  .log pre {
    margin: 6px 0 0;
    padding: 8px;
    border-radius: var(--radius-sm);
    background: var(--surface-2);
    color: var(--text-2);
    font-family: var(--font-mono);
    font-size: 11px;
    white-space: pre-wrap;
    overflow-x: auto;
  }
  .done {
    margin: var(--space-2) 0 0;
    color: var(--text-3);
    font-size: var(--text-xs);
  }
  .log {
    display: grid;
    grid-template-columns: 64px 54px 1fr;
    gap: 8px;
    align-items: baseline;
    padding: 3px 0;
  }
  .log pre {
    margin: 0;
    padding: 0;
    background: none;
    color: var(--text);
  }
  .lvl {
    font-size: 10.5px;
    font-weight: 700;
    text-transform: uppercase;
    color: var(--text-3);
  }
  .log.warning .lvl,
  .log.error .lvl {
    color: var(--danger);
  }
  .log .t {
    margin: 0;
  }

  .case {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 4px;
    border-bottom: 1px solid var(--border);
    font-size: var(--text-sm);
  }
  .badge {
    display: flex;
    color: var(--text-3);
  }
  .passed .badge {
    color: var(--ok);
  }
  .failed .badge {
    color: var(--danger);
  }
  .cname {
    font-weight: 600;
  }
  .sub {
    flex: 1;
    color: var(--text-3);
    font-size: var(--text-xs);
  }
  .case button {
    display: flex;
    padding: 4px;
    border: 0;
    border-radius: 5px;
    background: none;
    color: var(--text-3);
  }
  .case button:hover {
    background: var(--surface-hover);
    color: var(--text);
  }
  .diff {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--space-3);
    padding: var(--space-2);
    margin-bottom: var(--space-2);
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--danger) 6%, transparent);
  }
</style>
