export type View = 'editor' | 'dashboard' | 'studio';
export type Theme = 'light' | 'dark';

function readTheme(): Theme {
  try {
    const t = localStorage.getItem('bn-theme');
    if (t === 'light' || t === 'dark') return t;
  } catch {}
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function readView(): View {
  if (location.hash.startsWith('#/dashboard')) return 'dashboard';
  if (location.hash.startsWith('#/studio')) return 'studio';
  return 'editor';
}

class UI {
  theme = $state<Theme>(readTheme());
  view = $state<View>(readView());
  paletteOpen = $state(false);
  importOpen = $state(false);
  sideTab = $state<'inspector' | 'debug' | 'help'>('debug');
  /** node type shown in the Help tab when picked from the palette (null = follow the selection) */
  helpType = $state<string | null>(null);

  showHelp(type: string) {
    this.helpType = type;
    this.sideTab = 'help';
    this.sideOpen = true;
  }
  sideOpen = $state(true);

  constructor() {
    window.addEventListener('hashchange', () => (this.view = readView()));
  }

  setView(v: View) {
    location.hash = `#/${v}`;
  }

  toggleTheme() {
    this.theme = this.theme === 'dark' ? 'light' : 'dark';
    try {
      localStorage.setItem('bn-theme', this.theme);
    } catch {}
  }
}

export const ui = new UI();
