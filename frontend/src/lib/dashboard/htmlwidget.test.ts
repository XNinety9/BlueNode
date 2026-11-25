import { describe, expect, test } from 'vitest';
import { Bridge, buildSrcdoc, htmlWidgetName, publicConfig } from './htmlwidget';

const msg = (source: unknown, data: unknown) => ({ source, data }) as MessageEvent;

describe('buildSrcdoc', () => {
  test('csp comes first in a fragment, the bootstrap before the widget', () => {
    const doc = buildSrcdoc('<p>hi</p>', { '--bn-bg': '#fff' }, 'light');
    expect(doc).toContain("default-src 'none'");
    expect(doc.indexOf('Content-Security-Policy')).toBeLessThan(doc.indexOf('<script'));
    expect(doc.indexOf('window.bluenode')).toBeLessThan(doc.indexOf('<p>hi</p>'));
    expect(doc).toContain('--bn-bg:#fff');
    expect(doc).toContain('data-theme="light"');
  });

  test('csp comes first in a full document with its own csp', () => {
    const doc = buildSrcdoc(
      '<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="default-src *"><title>t</title></head><body>x</body></html>',
      {},
      'dark',
    );
    expect(doc.indexOf("default-src 'none'")).toBeLessThan(doc.indexOf('default-src *'));
    expect(doc.indexOf('window.bluenode')).toBeLessThan(doc.indexOf('default-src *'));
    expect(doc.match(/<html/gi)?.length).toBe(1);
    expect(doc).toContain('data-theme="dark"');
  });

  test('a full document without head gets one', () => {
    const doc = buildSrcdoc('<html><body>x</body></html>', {}, 'light');
    expect(doc.indexOf("default-src 'none'")).toBeLessThan(doc.indexOf('x</body>'));
  });

  test('no network in the policy', () => {
    const doc = buildSrcdoc('', {}, 'light');
    expect(doc).not.toContain('connect-src');
    expect(doc).toContain("img-src data: blob:");
  });
});

describe('Bridge', () => {
  test('ignores other sources and caps send at 20 per second', () => {
    const frame = {} as Window;
    const sent: unknown[] = [];
    let t = 0;
    const b = new Bridge(() => frame, (v) => sent.push(v), () => t);
    b.handle(msg({}, { bluenode: 1, kind: 'send', value: 'other' }));
    b.handle(msg(frame, { kind: 'send', value: 'no-tag' }));
    for (let i = 0; i < 25; i++) b.handle(msg(frame, { bluenode: 1, kind: 'send', value: i }));
    expect(sent.length).toBe(20);
    expect(sent[0]).toBe(0);
    t = 1001;
    b.handle(msg(frame, { bluenode: 1, kind: 'send', value: 'x' }));
    expect(sent.at(-1)).toBe('x');
  });

  test('two bridges keep their own frames', () => {
    const f1 = {} as Window;
    const f2 = {} as Window;
    const a: unknown[] = [];
    const b: unknown[] = [];
    const b1 = new Bridge(() => f1, (v) => a.push(v));
    const b2 = new Bridge(() => f2, (v) => b.push(v));
    for (const br of [b1, b2]) {
      br.handle(msg(f1, { bluenode: 1, kind: 'send', value: 1 }));
      br.handle(msg(f2, { bluenode: 1, kind: 'send', value: 2 }));
    }
    expect([a, b]).toEqual([[1], [2]]);
  });

  test('posts to the frame', () => {
    const posted: unknown[] = [];
    const frame = { postMessage: (m: unknown) => posted.push(m) } as unknown as Window;
    const b = new Bridge(() => frame, () => {});
    b.init(5, { a: 1 }, { '--bn-bg': '#000' }, 'dark');
    b.value(6);
    expect(posted).toEqual([
      { bluenode: 1, kind: 'init', value: 5, config: { a: 1 }, theme: { vars: { '--bn-bg': '#000' }, mode: 'dark' } },
      { bluenode: 1, kind: 'value', value: 6 },
    ]);
  });

  test('ready asks for init', () => {
    const frame = {} as Window;
    let ready = 0;
    const b = new Bridge(() => frame, () => {}, Date.now, () => ready++);
    b.handle(msg(frame, { bluenode: 1, kind: 'ready' }));
    expect(ready).toBe(1);
  });
});

describe('names and config', () => {
  test('which widget file a node shows', () => {
    expect(htmlWidgetName('html', { widget: 'house-plan' })).toBe('house-plan');
    expect(htmlWidgetName('html', { widget: '' })).toBe(null);
    expect(htmlWidgetName('html:meters/meter', {})).toBe('meters/meter');
    expect(htmlWidgetName('gauge', {})).toBe(null);
    expect(htmlWidgetName(null, {})).toBe(null);
  });

  test('password fields never reach the widget', () => {
    const schema = { properties: { label: { type: 'string' }, key: { type: 'string', format: 'password' } } };
    expect(publicConfig({ label: 'x', key: 'secret' }, schema)).toEqual({ label: 'x' });
  });
});
