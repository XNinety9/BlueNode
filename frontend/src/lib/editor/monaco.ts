// Monaco is big (~700 kB gzip): load it once, lazily, and preload it in the
// background as soon as the app is idle so opening a Function node is instant.
import type * as Monaco from 'monaco-editor';

let promise: Promise<typeof Monaco> | null = null;

function defineThemes(m: typeof Monaco) {
  m.editor.defineTheme('bn-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'comment', foreground: '6c7790', fontStyle: 'italic' },
      { token: 'keyword', foreground: 'c792ea' },
      { token: 'string', foreground: '9ece6a' },
      { token: 'number', foreground: 'ff9e64' },
    ],
    colors: {
      'editor.background': '#10141e',
      'editor.lineHighlightBackground': '#181e2b',
      'editorLineNumber.foreground': '#3a4459',
      'editorGutter.background': '#10141e',
    },
  });
  m.editor.defineTheme('bn-light', {
    base: 'vs',
    inherit: true,
    rules: [{ token: 'comment', foreground: '8a93a8', fontStyle: 'italic' }],
    colors: {
      'editor.background': '#f7f8fc',
      'editor.lineHighlightBackground': '#eef0f6',
      'editorLineNumber.foreground': '#b5bccb',
    },
  });
}

export function loadMonaco(): Promise<typeof Monaco> {
  promise ??= (async () => {
    const [m, { default: EditorWorker }] = await Promise.all([
      import('monaco-editor/editor/editor.api'),
      import('monaco-editor/editor/editor.worker?worker'),
      import('monaco-editor/languages/definitions/python/register'),
    ]);
    self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
    const monaco = m as unknown as typeof Monaco;
    defineThemes(monaco);
    return monaco;
  })();
  return promise;
}

export function preloadMonaco() {
  const idle = window.requestIdleCallback ?? ((cb: () => void) => setTimeout(cb, 1500));
  idle(() => void loadMonaco(), { timeout: 3000 });
}
