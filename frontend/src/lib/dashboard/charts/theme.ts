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

/** `color` with opacity `alpha`, as rgba(); a colour of another form (oklch…) is returned unchanged. */
export function withAlpha(color: string, alpha: number): string {
  const c = color.trim();
  let rgb: number[] | null = null;
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(c);
  if (hex) {
    const h = hex[1].length === 3 ? [...hex[1]].map((x) => x + x).join('') : hex[1];
    rgb = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  } else {
    const m = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/i.exec(c);
    if (m) rgb = [m[1], m[2], m[3]].map(Number);
  }
  return rgb ? `rgba(${rgb.join(', ')}, ${alpha})` : c;
}

/** Any CSS colour as #rrggbb, read back from a canvas pixel (the browser knows every colour syntax). */
function toHex(color: string): string {
  try {
    const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    if (!ctx) return color;
    ctx.fillStyle = '#000';
    ctx.fillStyle = color;
    ctx.fillRect(0, 0, 1, 1);
    const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data;
    return `#${[r, g, b].map((x) => x.toString(16).padStart(2, '0')).join('')}`;
  } catch {
    return color;
  }
}

export function readTheme(el: Element = document.documentElement): ChartTheme {
  const css = getComputedStyle(el);
  const v = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
  const accent = toHex(v('--accent', '#3b7bff'));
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
