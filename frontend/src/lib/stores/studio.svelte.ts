// Node Studio state: the node file being edited, live validation, the test
// bench (config + steps → run report) and saved test cases.
import { htmlWidgets } from './htmlwidgets.svelte';
import { api } from '../api';
import { defaultConfig, type JsonSchema } from '../catalog.svelte';
import { live } from './live.svelte';

export interface Problem {
  message: string;
  line: number | null;
  column: number | null;
  kind: 'error' | 'warning' | 'config';
}

export interface NodeDesc {
  type: string;
  label: string;
  category: string;
  icon: string;
  description: string;
  inputs: number;
  outputs: number;
  outputLabels?: string[] | null;
  widget?: string | null;
  config: JsonSchema;
  help?: string;
}

export interface Report {
  ok: boolean;
  nodes: NodeDesc[];
  problems: Problem[];
}

export type RunEvent =
  | { t: number; kind: 'step'; index: number }
  | { t: number; kind: 'output'; output: number; msg: Record<string, unknown> }
  | { t: number; kind: 'status'; status: { color: string; text: string } | null }
  | { t: number; kind: 'error'; message: string; line: number | null; traceback: string; step?: number; phase?: string }
  | { t: number; kind: 'widget'; value: unknown }
  | { t: number; kind: 'point'; value: number }
  | { t: number; kind: 'toast'; text: string; level: string };

export interface RunReport {
  ok: boolean;
  timeout?: boolean;
  events: RunEvent[];
  logs: { t: number; level: string; text: string }[];
  problems?: Problem[];
  duration_ms?: number;
}

export type Step = { kind: 'input'; text: string } | { kind: 'wait'; seconds: number } | { kind: 'widget'; text: string };

export interface Expectation {
  outputs: { output: number; msg: unknown }[];
  errors: string[];
}

export interface TestCase {
  name: string;
  type?: string | null;
  config: Record<string, unknown>;
  steps: ({ input: unknown } | { wait: number } | { widget: unknown })[];
  expect: Expectation;
}

export interface CaseResult {
  name: string;
  passed: boolean;
  expected: Expectation;
  actual: Expectation;
}

export interface FileItem {
  name: string;
  types: string[];
  ok: boolean;
  problems: Problem[];
  cases: number;
}

const strip = (m: unknown) =>
  m && typeof m === 'object' && !Array.isArray(m)
    ? Object.fromEntries(Object.entries(m as Record<string, unknown>).filter(([k]) => k !== '_msgid'))
    : m;

/** What a test case asserts — must match `outcome()` in the backend service. */
export function outcome(r: RunReport): Expectation {
  const errors = r.events.filter((e) => e.kind === 'error').map((e) => (e as { message: string }).message);
  errors.push(...(r.problems ?? []).filter((p) => p.kind === 'error' || p.kind === 'config').map((p) => p.message));
  return {
    outputs: r.events
      .filter((e) => e.kind === 'output')
      .map((e) => ({ output: (e as { output: number }).output, msg: strip((e as { msg: unknown }).msg) })),
    errors,
  };
}

let validateTimer: ReturnType<typeof setTimeout> | undefined;

class StudioStore {
  files = $state<FileItem[]>([]);
  current = $state<string | null>(null);
  code = $state('');
  saved = $state('');
  report = $state<Report | null>(null);
  /** last node descriptions that validated — the preview keeps them while the code is broken */
  lastNodes = $state<NodeDesc[]>([]);
  validating = $state(false);
  saving = $state(false);
  running = $state(false);
  /** node type tested when a file defines several */
  selectedType = $state<string | null>(null);
  config = $state<Record<string, unknown>>({});
  steps = $state<Step[]>([{ kind: 'input', text: '{\n  "payload": 21\n}' }]);
  result = $state<RunReport | null>(null);
  stepError = $state<string | null>(null);
  cases = $state<TestCase[]>([]);
  caseResults = $state<Record<string, CaseResult>>({});
  /** jump the editor to a line: { line, n } (n changes each time) */
  reveal = $state<{ line: number; n: number } | null>(null);

  dirty = $derived(this.code !== this.saved);

  // ---- HTML widgets (widgets/<name>.html): the editor shows a node file or a widget file
  mode = $state<'node' | 'widget'>('node');
  widget = $state<string | null>(null);
  html = $state('');
  htmlSaved = $state('');
  htmlDirty = $derived(this.html !== this.htmlSaved);
  /** a pack's widget: read-only */
  widgetReadonly = $derived(!!this.widget?.includes('/'));
  /** what drives the preview of a widget file opened alone */
  sample = $state('{\n  "salon": { "on": true, "temp": 21.5 }\n}');
  /** what the previewed widget sent (widget file alone) */
  sends = $state<unknown[]>([]);
  node = $derived.by(() => {
    const nodes = this.report?.nodes.length ? this.report.nodes : this.lastNodes;
    return nodes.find((n) => n.type === this.selectedType) ?? nodes[0] ?? null;
  });
  /** true while the preview shows the last valid version, not the current code */
  stale = $derived(!!this.report && !this.report.nodes.length && this.lastNodes.length > 0);
  errors = $derived((this.report?.problems ?? []).filter((p) => p.kind === 'error'));

  // ---------------------------------------------------------------- files

  async refresh() {
    this.files = await api.get<FileItem[]>('/api/studio/nodes');
  }

  async open(name: string) {
    // never lose work: the file being edited is saved first (saving always writes, even with errors)
    if (this.current && this.current !== name && this.dirty && !(await this.save())) return;
    if (this.mode === 'widget' && this.htmlDirty && !(await this.saveWidget())) return;
    this.mode = 'node';
    const data = await api.get<{ code: string; cases: TestCase[] }>(`/api/studio/nodes/${name}`);
    this.current = name;
    this.code = this.saved = data.code;
    this.cases = data.cases;
    this.caseResults = {};
    this.result = null;
    this.report = null;
    this.lastNodes = [];
    this.selectedType = null;
    this.config = {};
    await this.validate();
  }

  async create(name: string, template: string) {
    const res = await api.post<{ name: string }>('/api/studio/nodes', { name, template });
    await this.refresh();
    await this.open(res.name);
  }

  async remove() {
    if (!this.current) return;
    await fetch(`/api/studio/nodes/${this.current}`, { method: 'DELETE' });
    this.current = null;
    this.code = this.saved = '';
    this.report = null;
    this.result = null;
    await this.refresh();
  }

  async openWidget(name: string) {
    if (this.mode === 'widget' && this.widget === name) return; // already open: keep what is being typed
    if (this.current && this.dirty && !(await this.save())) return;
    if (this.mode === 'widget' && this.widget !== name && this.htmlDirty && !(await this.saveWidget())) return;
    const data = await api.get<{ html: string }>(`/api/html-widgets/${name.split('/').map(encodeURIComponent).join('/')}`);
    this.mode = 'widget';
    this.widget = name;
    this.html = this.htmlSaved = data.html;
    this.sends = [];
  }

  async createWidget(name: string, template: string) {
    await api.post('/api/studio/widgets', { name, template });
    await htmlWidgets.refreshList();
    await this.openWidget(name);
  }

  async saveWidget(): Promise<boolean> {
    if (!this.widget || this.widgetReadonly) return true;
    this.saving = true;
    try {
      await api.put(`/api/html-widgets/${this.widget}`, { html: this.html });
      this.htmlSaved = this.html;
      return true;
    } catch (e) {
      live.toast(`Widget not saved: ${e instanceof Error ? e.message : e}`, 'error');
      return false;
    } finally {
      this.saving = false;
    }
  }

  async removeWidget() {
    if (!this.widget || this.widgetReadonly) return;
    await api.del(`/api/html-widgets/${this.widget}`);
    this.widget = null;
    this.html = this.htmlSaved = '';
    this.mode = 'node';
    await htmlWidgets.refreshList();
  }

  async renameWidget(to: string) {
    if (!this.widget || this.widgetReadonly || to === this.widget) return;
    if (this.htmlDirty && !(await this.saveWidget())) return;
    await api.post(`/api/html-widgets/${this.widget}/rename`, { to });
    this.widget = to;
    await htmlWidgets.refreshList();
  }

  /** The previewed widget of a node sent something: it becomes a "Widget value" step of the test bench. */
  addWidgetStep(value: unknown) {
    this.steps.push({ kind: 'widget', text: JSON.stringify(value, null, 2) ?? 'null' });
  }

  setCode(code: string) {
    this.code = code;
    clearTimeout(validateTimer);
    validateTimer = setTimeout(() => this.validate(), 600);
  }

  async validate() {
    if (!this.current) return;
    const name = this.current;
    this.validating = true;
    try {
      const report = await api.post<Report>(`/api/studio/nodes/${name}/validate`, { code: this.code });
      if (this.current !== name) return; // another file was opened meanwhile
      this.report = report;
      if (report.nodes.length) this.lastNodes = report.nodes;
      this.syncConfig();
    } finally {
      this.validating = false;
    }
  }

  /** Keep the test config in line with the schema: add new fields' defaults, drop removed ones. */
  private syncConfig() {
    const n = this.node;
    if (!n) return;
    const defaults = defaultConfig({ config: n.config } as Parameters<typeof defaultConfig>[0]);
    const next: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(defaults)) next[k] = k in this.config ? this.config[k] : v;
    this.config = next;
  }

  /** Save the current file; false if it could not be saved. */
  async save(): Promise<boolean> {
    if (!this.current) return false;
    if (this.saving) return !this.dirty;
    const name = this.current;
    const code = this.code; // what is sent: text typed during the request stays unsaved
    this.saving = true;
    try {
      const report = await api.put<Report>(`/api/studio/nodes/${name}`, { code });
      if (this.current !== name) return true; // saved; another file is open now
      this.saved = code;
      this.report = report;
      if (report.nodes.length) this.lastNodes = report.nodes;
      this.syncConfig();
      await this.refresh();
      if (report.ok) live.toast(`Saved — “${this.node?.label ?? this.current}” is in the palette`, 'success', 2.5);
      else live.toast('Saved, but the node has errors: it is not available in the palette', 'warning');
      return true;
    } catch (e) {
      live.toast(`Save failed: ${e instanceof Error ? e.message : e}`, 'error');
      return false;
    } finally {
      this.saving = false;
    }
  }

  // ---------------------------------------------------------------- bench

  /** Steps as sent to the worker, or an error message if a JSON step is invalid. */
  private compiledSteps(): TestCase['steps'] | string {
    const out: TestCase['steps'] = [];
    for (const [i, s] of this.steps.entries()) {
      if (s.kind === 'wait') {
        out.push({ wait: Number(s.seconds) || 0 });
        continue;
      }
      let value: unknown;
      try {
        value = JSON.parse(s.text);
      } catch {
        return `Step ${i + 1}: invalid JSON`;
      }
      out.push(s.kind === 'input' ? { input: value } : { widget: value });
    }
    return out;
  }

  async run() {
    if (!this.current || this.running) return;
    const steps = this.compiledSteps();
    if (typeof steps === 'string') {
      this.stepError = steps;
      return;
    }
    this.stepError = null;
    this.running = true;
    try {
      this.result = await api.post<RunReport>(`/api/studio/nodes/${this.current}/run`, {
        code: this.code,
        type: this.node?.type ?? null,
        config: $state.snapshot(this.config),
        steps,
      });
    } catch (e) {
      live.toast(`Run failed: ${e instanceof Error ? e.message : e}`, 'error');
    } finally {
      this.running = false;
    }
  }

  addStep(kind: Step['kind']) {
    this.steps.push(
      kind === 'wait' ? { kind, seconds: 1 } : kind === 'input' ? { kind, text: '{\n  "payload": null\n}' } : { kind, text: 'true' },
    );
  }

  removeStep(i: number) {
    this.steps.splice(i, 1);
  }

  goto(line: number | null | undefined) {
    if (line) this.reveal = { line, n: (this.reveal?.n ?? 0) + 1 };
  }

  // ---------------------------------------------------------------- cases

  async saveCase(name: string) {
    if (!this.current || !this.result) return;
    const steps = this.compiledSteps();
    if (typeof steps === 'string') return;
    const c: TestCase = {
      name: name.trim() || `case ${this.cases.length + 1}`,
      type: this.node?.type ?? null,
      config: $state.snapshot(this.config) as Record<string, unknown>,
      steps,
      expect: outcome(this.result),
    };
    await this.writeCases([...this.cases.filter((x) => x.name !== c.name), c]);
    this.caseResults[c.name] = { name: c.name, passed: true, expected: c.expect, actual: c.expect };
    live.toast(`Test case “${c.name}” saved — nodes/tests/test_${this.current}.py updated`, 'success', 3);
  }

  async deleteCase(name: string) {
    await this.writeCases(this.cases.filter((c) => c.name !== name));
    delete this.caseResults[name];
  }

  /** Load a saved case into the bench (config + steps). */
  loadCase(c: TestCase) {
    this.config = { ...this.config, ...c.config };
    this.steps = c.steps.map((s) =>
      'wait' in s
        ? { kind: 'wait', seconds: s.wait }
        : 'input' in s
          ? { kind: 'input', text: JSON.stringify(s.input, null, 2) }
          : { kind: 'widget', text: JSON.stringify(s.widget) },
    );
    if (c.type) this.selectedType = c.type;
  }

  private async writeCases(cases: TestCase[]) {
    if (!this.current) return;
    await api.put(`/api/studio/nodes/${this.current}/cases`, { cases });
    this.cases = cases;
    await this.refresh();
  }

  async runCases() {
    if (!this.current || !this.cases.length) return;
    this.running = true;
    try {
      const results = await api.post<CaseResult[]>(`/api/studio/nodes/${this.current}/cases/run`, { code: this.code });
      this.caseResults = Object.fromEntries(results.map((r) => [r.name, r]));
      const failed = results.filter((r) => !r.passed).length;
      live.toast(
        failed ? `${failed} of ${results.length} test cases failed` : `All ${results.length} test cases passed`,
        failed ? 'error' : 'success',
        2.5,
      );
    } finally {
      this.running = false;
    }
  }
}

export const studio = new StudioStore();
