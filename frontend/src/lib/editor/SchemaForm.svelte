<script lang="ts">
  // Generic form generated from a JSON Schema — the real product feeds it the
  // schema of each node's Pydantic Config model. No per-node UI code needed.
  import type { JsonSchema } from '../catalog';
  import CodeEditor from './CodeEditor.svelte';
  import { dashboard } from '../stores/dashboard.svelte';

  // enum options keep their JSON type (QoS 0/1/2 are numbers, not strings)
  const pick = (opts: (string | number)[], raw: string) => opts.find((o) => String(o) === raw) ?? raw;

  let {
    schema,
    values,
    onchange,
  }: {
    schema: JsonSchema;
    values: Record<string, unknown>;
    onchange: (key: string, value: unknown) => void;
  } = $props();

  const fields = $derived(Object.entries(schema.properties));
</script>

<div class="form">
  {#each fields as [key, p] (key)}
    {@const v = values[key]}
    {#if p.type === 'boolean'}
      <label class="check">
        <input type="checkbox" checked={Boolean(v)} onchange={(e) => onchange(key, e.currentTarget.checked)} />
        <span class="box"></span>
        <span>{p.title ?? key}</span>
      </label>
    {:else}
      <div class="field" class:wide={p.format === 'code'}>
        <label for="f-{key}">{p.title ?? key}</label>
        {#if p.format === 'code'}
          <CodeEditor value={String(v ?? '')} onchange={(s) => onchange(key, s)} height={300} />
        {:else if p.format === 'dashboard-page'}
          <select id="f-{key}" class="input" value={v} onchange={(e) => onchange(key, e.currentTarget.value)}>
            {#each dashboard.pages.includes(String(v)) ? dashboard.pages : [...dashboard.pages, String(v)] as page}
              <option value={page}>{page}</option>
            {/each}
          </select>
        {:else if p.enum}
          <div class="seg">
            {#if p.enum.length <= 4}
              {#each p.enum as opt}
                <button class:active={v === opt} onclick={() => onchange(key, opt)}>{opt}</button>
              {/each}
            {:else}
              <select
                id="f-{key}"
                class="input"
                value={String(v)}
                onchange={(e) => onchange(key, pick(p.enum!, e.currentTarget.value))}
              >
                {#each p.enum as opt}<option value={opt}>{opt}</option>{/each}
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
            oninput={(e) => onchange(key, e.currentTarget.valueAsNumber)}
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
        {#if p.description}<p class="help">{p.description}</p>{/if}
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
  .help {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--text-3);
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
</style>
