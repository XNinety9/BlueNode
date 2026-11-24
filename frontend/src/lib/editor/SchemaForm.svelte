<script lang="ts">
  // Generic form generated from a JSON Schema — the real product feeds it the
  // schema of each node's Pydantic Config model. No per-node UI code needed.
  import type { FieldError, JsonSchema } from '../catalog.svelte';
  import CodeEditor from './CodeEditor.svelte';
  import { dashboard } from '../stores/dashboard.svelte';
  import { flows } from '../stores/flows.svelte';
  import { links } from './linkstate.svelte';
  import { typeOf, type JsonSchemaProp } from '../catalog.svelte';
  import { checkField, fieldHint } from './fieldcheck';
  import { fieldtexts, fill } from './fieldtexts';
  import { Check, Plus, Trash2 } from '@lucide/svelte';
  import { addRow, asRows, envVarProblems, removeRow, setRow } from './envvars';

  // enum options keep their JSON type (QoS 0/1/2 are numbers, not strings)
  const pick = (opts: (string | number)[], raw: string) => opts.find((o) => String(o) === raw) ?? raw;

  let {
    schema,
    values,
    onchange,
    nodeId,
    serverErrors = [],
  }: {
    schema: JsonSchema;
    values: Record<string, unknown>;
    onchange: (key: string, value: unknown) => void;
    /** the node being edited (for node pickers) */
    nodeId?: string;
    /** config errors the runtime found for this node (its last deploy, or its last check) */
    serverErrors?: FieldError[];
  } = $props();

  function visible(p: JsonSchemaProp): boolean {
    const cond = p['x-show-if'];
    if (!cond) return true;
    return Object.entries(cond).every(([k, want]) =>
      Array.isArray(want) ? want.includes(values[k]) : values[k] === want,
    );
  }

  const fields = $derived(Object.entries(schema.properties).filter(([, p]) => visible(p)));
  const visibleKeys = $derived(new Set(fields.map(([key]) => key)));
  const titleOf = (key: string) => schema.properties[key]?.title ?? key;

  /** What is shown under a field: its error (the browser's first), else its hint; and where the server found it. */
  type Status = { error?: string; hint?: string; instance?: string };
  function statusOf(key: string, p: JsonSchemaProp, v: unknown): Status {
    const check = checkField(p, v);
    const served = serverErrors.filter((e) => e.field === key);
    const error = !check.ok
      ? check.message
      : served.length
        ? served.map((e) => e.message).join(fieldtexts['hint.joiner'])
        : undefined;
    return {
      error,
      hint: check.ok && check.placeholder ? fieldtexts.checkedAtStart : fieldHint(p) || undefined,
      instance: instanceLine([...new Set(served.flatMap((e) => e.instances ?? []))]),
    };
  }

  function instanceLine(ids: string[]): string | undefined {
    if (ids.length === 0) return undefined;
    const list = ids.map((id) => flows.instanceLabel(id)).join(fieldtexts['instance.separator']);
    return fill(fieldtexts['instance.in'], { list });
  }

  /** " (shown when …)" for a hidden field, from its x-show-if. */
  function shownWhen(key: string): string {
    const cond = schema.properties[key]?.['x-show-if'];
    if (!cond) return '';
    const conditions = Object.entries(cond)
      .map(([k, want]) =>
        fill(fieldtexts['hidden.condition'], {
          key: titleOf(k),
          value: (Array.isArray(want) ? want : [want]).map(String).join(fieldtexts['hidden.or']),
        }),
      )
      .join(fieldtexts['hidden.and']);
    return ' ' + fill(fieldtexts['hidden.shown_when'], { conditions });
  }

  /** Server errors no visible field shows: on a hidden field, or on the node as a whole. */
  const formErrors = $derived(
    serverErrors
      .filter((e) => e.field === '' || !visibleKeys.has(e.field))
      .map((e) => ({
        text: (e.field === '' ? '' : `${titleOf(e.field)}: `) + e.message + shownWhen(e.field),
        instance: instanceLine(e.instances ?? []),
      })),
  );

  // other nodes of the same flow, for node-list fields
  const siblings = $derived(
    (nodeId ? flows.tabOf(nodeId)?.nodes ?? [] : []).filter((n) => n.id !== nodeId && n.data.type !== 'comment'),
  );

  function toggle(key: string, id: string) {
    const list = Array.isArray(values[key]) ? (values[key] as string[]) : [];
    onchange(key, list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  }
</script>

{#snippet notes(st: Status)}
  {#if st.error}<p class="help err">{st.error}</p>{:else if st.hint}<p class="help">{st.hint}</p>{/if}
  {#if st.instance}<p class="help">{st.instance}</p>{/if}
{/snippet}

<div class="form">
  {#if formErrors.length}
    <ul class="form-errors">
      {#each formErrors as e}
        <li>
          {e.text}
          {#if e.instance}<span class="inst">{e.instance}</span>{/if}
        </li>
      {/each}
    </ul>
  {/if}
  {#each fields as [key, p] (key)}
    {@const v = values[key]}
    {@const st = statusOf(key, p, v)}
    {#if p.type === 'boolean'}
      <div class="bool" class:invalid={st.error !== undefined}>
        <label class="check">
          <input type="checkbox" checked={Boolean(v)} onchange={(e) => onchange(key, e.currentTarget.checked)} />
          <span class="box"></span>
          <span>{p.title ?? key}</span>
        </label>
        {@render notes(st)}
      </div>
    {:else}
      <div class="field" class:wide={p.format === 'code'} class:invalid={st.error !== undefined}>
        <label for="f-{key}">{p.title ?? key}</label>
        {#if p.format === 'env-vars'}
          {@const rows = asRows(v)}
          {@const problems = envVarProblems(rows)}
          <div class="envvars">
            {#each rows as r, i (i)}
              <div class="envrow">
                <input class="input" placeholder="NAME" value={r.name} aria-label="Name"
                  oninput={(e) => onchange(key, setRow(rows, i, { name: e.currentTarget.value }))} />
                <input class="input" placeholder="value" value={r.value} aria-label="Value"
                  type={r.secret ? 'password' : 'text'}
                  oninput={(e) => onchange(key, setRow(rows, i, { value: e.currentTarget.value }))} />
                <label class="secret" title="Kept in secrets.yaml, not in the flow file">
                  <input type="checkbox" checked={r.secret}
                    onchange={(e) => onchange(key, setRow(rows, i, { secret: e.currentTarget.checked }))} /> secret
                </label>
                <button class="icon" aria-label="Remove variable" onclick={() => onchange(key, removeRow(rows, i))}>
                  <Trash2 size={13} />
                </button>
              </div>
              {#if problems[i]}<p class="help err">{r.name || 'name'}: {problems[i]}</p>{/if}
            {/each}
            <button class="add" onclick={() => onchange(key, addRow(rows))}><Plus size={13} /> Add variable</button>
          </div>
        {:else if p.format === 'flow-tab-list'}
          {@const chosen = Array.isArray(v) ? (v as string[]) : []}
          <div class="picker">
            {#each flows.tabs.filter((t) => t.kind === 'flow') as tab (tab.id)}
              <button class="pick" class:on={chosen.includes(tab.id)} onclick={() => toggle(key, tab.id)}>
                <span class="tick">{#if chosen.includes(tab.id)}<Check size={11} strokeWidth={3} />{/if}</span>
                <span class="nm">{tab.label}</span>
              </button>
            {/each}
            {#each chosen.filter((id) => !flows.tabs.some((t) => t.id === id)) as gone (gone)}
              <button class="pick on" onclick={() => toggle(key, gone)}>
                <span class="tick"><Check size={11} strokeWidth={3} /></span><span class="nm">{gone} (missing)</span>
              </button>
            {/each}
          </div>
          <p class="help">{chosen.length ? `${chosen.length} selected` : 'All pages'}</p>
        {:else if p.format === 'node-list'}
          {@const selected = Array.isArray(v) ? (v as string[]) : []}
          <div class="picker">
            {#each siblings as n (n.id)}
              {@const t = typeOf(n.data.type)}
              <button class="pick" class:on={selected.includes(n.id)} onclick={() => toggle(key, n.id)}>
                <span class="tick">{#if selected.includes(n.id)}<Check size={11} strokeWidth={3} />{/if}</span>
                <span class="sw" style="background: var(--cat-{t.category})"></span>
                <span class="nm">{n.data.config.name || t.label}</span>
                <span class="ty">{t.label}</span>
              </button>
            {:else}
              <p class="help">No other node in this flow.</p>
            {/each}
          </div>
          <p class="help">{selected.length} selected</p>
        {:else if p.format === 'code'}
          <CodeEditor value={String(v ?? '')} onchange={(s) => onchange(key, s)} height={300} />
        {:else if p.format === 'value' || p.format === 'template' || p.format === 'shell'}
          <CodeEditor value={String(v ?? '')} onchange={(s) => onchange(key, s)} format={p.format} compact />
        {:else if p.format === 'server-ref'}
          <select id="f-{key}" class="input" value={String(v ?? '')} onchange={(e) => onchange(key, e.currentTarget.value)}>
            {#each flows.tabs as tab (tab.id)}
              {#each tab.nodes.filter((n) => { const p = typeOf(n.data.type).provides; return p && p !== '*'; }) as n (n.id)}
                <option value={n.id}>{n.data.config.name || typeOf(n.data.type).label} — {tab.label}</option>
              {/each}
            {/each}
            {#if v && !flows.findNode(String(v))}<option value={String(v)}>{String(v)} (deleted)</option>{/if}
          </select>
        {:else if p.format === 'flow-tab'}
          <select id="f-{key}" class="input" value={String(v ?? '')} onchange={(e) => onchange(key, e.currentTarget.value)}>
            <option value="">This flow</option>
            {#each flows.tabs.filter((t) => t.kind === 'flow') as tab (tab.id)}
              <option value={tab.id}>{tab.label}</option>
            {/each}
            {#if v && !flows.tabs.some((t) => t.id === v)}<option value={String(v)}>{String(v)} (missing)</option>{/if}
          </select>
        {:else if p.format === 'link-channel'}
          <input id="f-{key}" class="input" value={String(v ?? '')} list="ch-{key}" oninput={(e) => onchange(key, e.currentTarget.value)} />
          <datalist id="ch-{key}">
            {#each links.channels as ch (ch)}<option value={ch}></option>{/each}
          </datalist>
        {:else if p.format === 'dashboard-page'}
          <select id="f-{key}" class="input" value={v} onchange={(e) => onchange(key, e.currentTarget.value)}>
            {#each dashboard.knownPages.includes(String(v)) ? dashboard.knownPages : [...dashboard.knownPages, String(v)] as page}
              <option value={page}>{page}</option>
            {/each}
          </select>
        {:else if p.enum}
          <div class="seg">
            {#if p.enum.length <= 4}
              {#each p.enum as opt, i}
                <button class:active={v === opt} onclick={() => onchange(key, opt)}>{p.enumLabels?.[i] ?? opt}</button>
              {/each}
            {:else}
              <select
                id="f-{key}"
                class="input"
                value={String(v)}
                onchange={(e) => onchange(key, pick(p.enum!, e.currentTarget.value))}
              >
                {#each p.enum as opt, i}<option value={opt}>{p.enumLabels?.[i] ?? opt}</option>{/each}
              </select>
            {/if}
          </div>
        {:else if p.format === 'textarea'}
          <textarea
            id="f-{key}"
            class="input area"
            rows="4"
            value={String(v ?? '')}
            oninput={(e) => onchange(key, e.currentTarget.value)}
          ></textarea>
        {:else if p.format === 'color'}
          <div class="color">
            <input type="color" value={String(v)} oninput={(e) => onchange(key, e.currentTarget.value)} />
            <span class="mono">{v}</span>
          </div>
        {:else if p.type === 'number' || p.type === 'integer'}
          <input
            id="f-{key}"
            class="input mono"
            type="number"
            min={p.minimum}
            max={p.maximum}
            step={p.type === 'integer' ? 1 : 'any'}
            value={v as number}
            oninput={(e) => {
              // an empty or half-typed number ("-", "1e") is not a value yet: keep the last valid one
              const n = e.currentTarget.valueAsNumber;
              if (Number.isFinite(n)) onchange(key, n);
            }}
          />
        {:else}
          <input
            id="f-{key}"
            class="input"
            class:mono={key === 'topic' || key === 'url' || key === 'path' || key === 'property'}
            value={String(v ?? '')}
            placeholder={key === 'name' ? 'Optional' : ''}
            list={p.examples ? `ex-${key}` : undefined}
            oninput={(e) => onchange(key, e.currentTarget.value)}
          />
          {#if p.examples}
            <datalist id="ex-{key}">
              {#each p.examples as ex}<option value={String(ex)}></option>{/each}
            </datalist>
          {/if}
        {/if}
        {@render notes(st)}
      </div>
    {/if}
  {/each}
</div>

<style>
  .form {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .field > label {
    font-size: var(--text-sm);
    font-weight: 550;
    color: var(--text-2);
  }
  .picker {
    display: flex;
    flex-direction: column;
    max-height: 220px;
    overflow-y: auto;
    padding: 4px;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--surface-2);
  }
  .pick {
    display: flex;
    align-items: center;
    gap: 8px;
    height: 30px;
    padding: 0 6px;
    border: 0;
    border-radius: 6px;
    background: none;
    font-size: var(--text-sm);
    text-align: left;
  }
  .pick:hover {
    background: var(--surface-hover);
  }
  .tick {
    display: grid;
    place-items: center;
    width: 15px;
    height: 15px;
    border: 1.5px solid var(--border-strong);
    border-radius: 4px;
    color: var(--accent-contrast);
  }
  .pick.on .tick {
    background: var(--accent);
    border-color: var(--accent);
  }
  .sw {
    width: 7px;
    height: 7px;
    border-radius: 2px;
  }
  .nm {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ty {
    color: var(--text-3);
    font-size: var(--text-xs);
  }
  .help {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--text-3);
  }
  .help.err {
    color: var(--danger);
  }
  .form-errors {
    margin: 0;
    padding: 8px 12px 8px 28px;
    border: 1px solid color-mix(in srgb, var(--danger) 40%, var(--border));
    border-radius: var(--radius-sm);
    background: color-mix(in srgb, var(--danger) 8%, transparent);
    color: var(--danger);
    font-size: var(--text-sm);
    line-height: 1.5;
  }
  .form-errors li + li {
    margin-top: 4px;
  }
  .inst {
    display: block;
    font-size: var(--text-xs);
    color: var(--text-3);
  }
  .invalid .input,
  .invalid .picker,
  .invalid .seg button {
    border-color: var(--danger);
  }
  .invalid .input {
    box-shadow: 0 0 0 1px var(--danger);
  }
  .bool {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .bool.invalid .box {
    border-color: var(--danger);
  }
  .area {
    height: auto;
    padding: 8px var(--space-3);
    resize: vertical;
    line-height: 1.5;
  }
  select.input {
    appearance: none;
    cursor: pointer;
  }

  .seg {
    display: flex;
  }
  .seg button {
    flex: 1;
    height: 32px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text-2);
    font-size: var(--text-sm);
    font-weight: 500;
    transition: all var(--dur-fast) var(--ease);
  }
  .seg button + button {
    border-left: 0;
  }
  .seg button:first-child {
    border-radius: var(--radius-sm) 0 0 var(--radius-sm);
  }
  .seg button:last-child {
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  }
  .seg button.active {
    background: var(--accent-soft);
    color: var(--accent);
    border-color: color-mix(in srgb, var(--accent) 40%, var(--border));
    font-weight: 600;
  }
  .seg select {
    flex: 1;
  }

  .check {
    position: relative;
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: var(--text-sm);
    color: var(--text);
    cursor: pointer;
  }
  .check input {
    position: absolute;
    opacity: 0;
  }
  .box {
    width: 32px;
    height: 18px;
    border-radius: 999px;
    background: var(--surface-3);
    border: 1px solid var(--border-strong);
    position: relative;
    transition: background var(--dur) var(--ease);
  }
  .box::after {
    content: '';
    position: absolute;
    top: 2px;
    left: 2px;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #fff;
    box-shadow: var(--shadow-sm);
    transition: translate var(--dur) var(--ease);
  }
  .check input:checked + .box {
    background: var(--accent);
    border-color: var(--accent);
  }
  .check input:checked + .box::after {
    translate: 14px 0;
  }
  .check input:focus-visible + .box {
    box-shadow: 0 0 0 3px var(--accent-soft);
  }

  .color {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .color input {
    width: 34px;
    height: 34px;
    padding: 0;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: none;
    cursor: pointer;
  }
  .envvars { display: flex; flex-direction: column; gap: 4px; }
  .envrow { display: grid; grid-template-columns: 1fr 1.4fr auto auto; gap: 4px; align-items: center; }
  .envrow .secret { display: flex; align-items: center; gap: 3px; font-size: 11px; opacity: 0.8; }
  .envrow .icon, .envvars .add { background: none; border: none; color: inherit; cursor: pointer; opacity: 0.75; }
  .envvars .add { display: flex; align-items: center; gap: 4px; font-size: 12px; padding: 2px 0; align-self: flex-start; }
</style>
