// The app's colours and font, for ECharts: read from the CSS variables, so charts follow light and dark.

export interface ChartTheme {
  text: string;
  muted: string;
  border: string;
  accent: string;
  surface: string;
  font: string;
  /** series colours, the accent first; mid tones that read on light and dark backgrounds */
  palette: string[];
}

const OTHERS = ['#f59e0b', '#10b981', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#84cc16'];

export function readTheme(el: Element = document.documentElement): ChartTheme {
  const css = getComputedStyle(el);
  const v = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
  const accent = v('--accent', '#3b7bff');
  return {
    text: v('--text', '#1a1d24'),
    muted: v('--text-3', '#8a8f99'),
    border: v('--border', '#e3e5ea'),
    accent,
    surface: v('--surface', '#ffffff'),
    font: v('--font-sans', 'sans-serif'),
    palette: [accent, ...OTHERS],
  };
}
