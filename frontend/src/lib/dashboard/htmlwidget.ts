// HTML widgets: a widget file shown in a sandboxed iframe, talking to BlueNode by postMessage.
//
// The frame is `sandbox="allow-scripts"` without `allow-same-origin`: an opaque origin, no cookies, no
// storage, no access to this page. Its document (srcdoc) starts with a CSP that allows no network, then
// the theme variables, then the bootstrap defining `window.bluenode`, then the widget's own HTML.

export const CSP =
  "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:";

export const SEND_PER_SECOND = 20;

export type Mode = 'light' | 'dark';
export type ThemeVars = Record<string, string>;

/** app CSS variable -> the name a widget sees */
const VARS: [string, string][] = [
  ['--bn-bg', '--surface'],
  ['--bn-surface', '--surface-2'],
  ['--bn-text', '--text'],
  ['--bn-muted', '--text-3'],
  ['--bn-border', '--border'],
  ['--bn-accent', '--accent'],
  ['--bn-ok', '--ok'],
  ['--bn-warn', '--warn'],
  ['--bn-danger', '--danger'],
  ['--bn-font', '--font-sans'],
];

/** The app's current colours and font, under the names widgets use. */
export function themeVars(el: Element = document.documentElement): ThemeVars {
  const css = getComputedStyle(el);
  return Object.fromEntries(VARS.map(([ours, app]) => [ours, css.getPropertyValue(app).trim()]));
}

const BOOTSTRAP = `(function () {
  var value, has = false, cfg = {}, theme = 'light', onV = [], onT = [];
  function post(m) { m.bluenode = 1; parent.postMessage(m, '*'); }
  function call(fns, arg) { fns.forEach(function (f) { try { f(arg); } catch (e) { console.error(e); } }); }
  function vars(v) { var s = document.documentElement.style; for (var k in v) s.setProperty(k, v[k]); }
  window.bluenode = {
    get value() { return value; },
    get config() { return cfg; },
    get theme() { return theme; },
    onValue: function (f) { onV.push(f); if (has) call([f], value); },
    onTheme: function (f) { onT.push(f); },
    send: function (v) { post({ kind: 'send', value: v }); }
  };
  addEventListener('message', function (e) {
    var d = e.data;
    if (e.source !== parent || !d || d.bluenode !== 1) return;
    if (d.kind === 'init' || d.kind === 'config') cfg = d.config || {};
    if (d.kind === 'init' || d.kind === 'theme') {
      theme = d.theme.mode; vars(d.theme.vars);
      document.documentElement.setAttribute('data-theme', theme);
      if (d.kind === 'theme') call(onT, theme);
    }
    if ((d.kind === 'init' && d.value !== undefined) || d.kind === 'value') { value = d.value; has = true; call(onV, value); }
  });
  post({ kind: 'ready' });
})();`;

function styleOf(vars: ThemeVars): string {
  const decl = Object.entries(vars)
    .map(([k, v]) => `${k}:${String(v).replace(/[<>{};]/g, '')}`)
    .join(';');
  return `:root{${decl}}html,body{margin:0;height:100%;background:transparent;color:var(--bn-text);font-family:var(--bn-font)}`;
}

/** The iframe's document: our CSP, the theme, the bootstrap, then the widget (a fragment or a full document). */
export function buildSrcdoc(html: string, vars: ThemeVars, mode: Mode): string {
  const ours =
    `<meta http-equiv="Content-Security-Policy" content="${CSP}">` +
    `<meta charset="utf-8"><style>${styleOf(vars)}</style><script>${BOOTSTRAP}</script>`;
  if (!/<html[\s>]/i.test(html)) {
    return `<!doctype html><html data-theme="${mode}"><head>${ours}</head><body>${html}</body></html>`;
  }
  let doc = html.replace(/<html([\s>])/i, `<html data-theme="${mode}"$1`);
  if (/<head[\s>]/i.test(doc)) return doc.replace(/<head([^>]*)>/i, `<head$1>${ours}`);
  return doc.replace(/<html([^>]*)>/i, `<html$1><head>${ours}</head>`);
}

type Incoming = { bluenode?: unknown; kind?: unknown; value?: unknown };

/** The parent's side of one widget frame. */
export class Bridge {
  private sends: number[] = [];

  constructor(
    private frame: () => Window | null,
    private post: (value: unknown) => void,
    private now: () => number = Date.now,
    private onReady: () => void = () => {},
  ) {}

  /** A message event of this page: only that frame's, only ours. */
  handle(e: MessageEvent): void {
    const frame = this.frame();
    const d = e.data as Incoming;
    if (!frame || e.source !== frame || !d || d.bluenode !== 1) return;
    if (d.kind === 'ready') this.onReady();
    else if (d.kind === 'send') {
      const t = this.now();
      this.sends = this.sends.filter((s) => t - s < 1000);
      if (this.sends.length >= SEND_PER_SECOND) return;
      this.sends.push(t);
      this.post(d.value);
    }
  }

  private send(m: Record<string, unknown>) {
    this.frame()?.postMessage({ bluenode: 1, ...m }, '*');
  }

  init(value: unknown, config: Record<string, unknown>, vars: ThemeVars, mode: Mode) {
    this.send({ kind: 'init', value, config, theme: { vars, mode } });
  }
  value(value: unknown) {
    this.send({ kind: 'value', value });
  }
  theme(vars: ThemeVars, mode: Mode) {
    this.send({ kind: 'theme', theme: { vars, mode } });
  }
  config(config: Record<string, unknown>) {
    this.send({ kind: 'config', config });
  }
}

/** The widget file a node shows: `ui-html` names it in its config, a Studio node in its kind. */
export function htmlWidgetName(kind: string | null | undefined, config: Record<string, unknown>): string | null {
  if (kind === 'html') return typeof config.widget === 'string' && config.widget ? config.widget : null;
  if (kind?.startsWith('html:')) return kind.slice(5) || null;
  return null;
}

/** The node's settings a widget may see: never a password field. */
export function publicConfig(
  config: Record<string, unknown>,
  schema: { properties?: object } | undefined,
): Record<string, unknown> {
  const props = (schema?.properties ?? {}) as Record<string, { format?: unknown } | undefined>;
  return Object.fromEntries(Object.entries(config).filter(([k]) => props[k]?.format !== 'password'));
}
