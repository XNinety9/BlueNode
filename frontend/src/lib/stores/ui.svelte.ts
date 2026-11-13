export type View = 'editor' | 'dashboard';
export type Theme = 'light' | 'dark';

function readTheme(): Theme {
  try {
    const t = localStorage.getItem('bn-theme');
    if (t === 'light' || t === 'dark') return t;
  } catch {}
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function readView(): View {
  return location.hash.startsWith('#/dashboard') ? 'dashboard' : 'editor';
}

class UI {
  theme = $state<Theme>(readTheme());
  view = $state<View>(readView());
  paletteOpen = $state(false);
  sideTab = $state<'inspector' | 'debug'>('debug');
  sideOpen = $state(true);

  constructor() {
    window.addEventListener('hashchange', () => (this.view = readView()));
  }

  setView(v: View) {
    location.hash = v === 'dashboard' ? '#/dashboard' : '#/editor';
  }

  toggleTheme() {
    this.theme = this.theme === 'dark' ? 'light' : 'dark';
    try {
      localStorage.setItem('bn-theme', this.theme);
    } catch {}
  }
}

export const ui = new UI();
