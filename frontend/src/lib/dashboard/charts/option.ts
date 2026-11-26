// The ECharts option of a chart: from its kind, its data and its settings, in the app's theme. Pure, so
// every kind is tested without a browser; ChartWidget.svelte only draws what this returns.
import type { EChartsOption } from 'echarts';
import type { History } from './history';
import { KINDS, type Categories, type Ctx } from './kinds';
import type { ChartTheme } from './theme';

export interface ChartInput {
  kind: string;
  config: Record<string, unknown>;
  /** time kinds: the streamed points */
  history?: History;
  /** other kinds: the node's value */
  value?: { shape: string; data?: Record<string, unknown> };
}

const num = (v: unknown): number | undefined => {
  if (typeof v !== 'string' || !v.trim()) return undefined;
  const n = Number(v);
  return Number.isFinite(n) ? n : undefined;
};

const fmtTime = (t: number) => new Date(t).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });

/** The data of the chart, when it has some of its kind's shape; null for an empty or mismatched chart. */
function dataOf(input: ChartInput, shape: string): History | Categories | null {
  if (shape === 'time') {
    const h = input.history;
    return h && Object.values(h).some((ps) => ps.some((p) => p.v != null)) ? h : null;
  }
  const v = input.value;
  if (!v || v.shape !== shape || !v.data) return null;
  const c = v.data as unknown as Categories;
  return c.labels?.length && Object.keys(c.series ?? {}).length ? c : null;
}

export function chartOption(input: ChartInput, theme: ChartTheme): EChartsOption | null {
  const kind = KINDS[input.kind];
  if (!kind) return null;
  const data = dataOf(input, kind.shape);
  if (!data) return null;
  const cfg = input.config;
  const ctx: Ctx = { config: cfg, theme, defaultName: (cfg.label as string) || 'Value' };
  const series = kind.series(data, ctx);
  const named = series.filter((s) => s.type !== 'effectScatter').length;
  const legend = cfg.legend === 'show' || (cfg.legend !== 'hide' && (kind.family === 'round' ? input.kind !== 'radar' || named > 1 : named > 1));
  const unit = typeof cfg.unit === 'string' && cfg.unit ? ` ${cfg.unit}` : '';
  const text = { color: theme.muted, fontFamily: theme.font, fontSize: 10.5 };

  const base: EChartsOption = {
    color: theme.palette,
    textStyle: { fontFamily: theme.font, color: theme.text },
    animationDuration: 300,
    legend: { show: legend, top: 0, textStyle: { color: theme.text }, icon: 'roundRect', itemWidth: 10, itemHeight: 10 },
    tooltip: {
      trigger: kind.family === 'round' ? 'item' : 'axis',
      backgroundColor: theme.surface,
      borderColor: theme.border,
      textStyle: { color: theme.text, fontFamily: theme.font },
      valueFormatter: (v) => `${typeof v === 'number' ? Math.round(v * 100) / 100 : v}${unit}`,
    },
    series,
  };
  if (kind.family === 'round') {
    if (input.kind !== 'radar') return base;
    const c = data as Categories;
    const max = Math.max(...Object.values(c.series).flatMap((s) => Object.values(s)), 0);
    return {
      ...base,
      radar: {
        indicator: c.labels.map((l) => ({ name: l, max: max > 0 ? max * 1.1 : 1 })),
        axisName: { color: theme.muted },
        splitLine: { lineStyle: { color: theme.border } },
        splitArea: { show: false },
        axisLine: { lineStyle: { color: theme.border } },
      },
    };
  }

  const bars = series.some((s) => s.type === 'bar');
  const values = {
    type: 'value' as const,
    scale: !bars, // bars start at zero; lines and points fit their values
    min: num(cfg.y_min),
    max: num(cfg.y_max),
    axisLabel: { ...text, formatter: (v: number) => `${v}${unit}` },
    splitLine: { lineStyle: { color: theme.border, type: 'dashed' as const } },
  };
  const grid = { left: 8, right: 14, top: legend ? 28 : 10, bottom: kind.family === 'time' ? 22 : 8, containLabel: true };

  if (kind.family === 'time') {
    return {
      ...base,
      grid,
      xAxis: {
        type: 'time',
        axisLabel: { ...text, formatter: (t: number) => fmtTime(t), hideOverlap: true },
        axisLine: { lineStyle: { color: theme.border } },
        splitLine: { show: false },
      },
      yAxis: values,
      graphic: input.kind === 'area' ? [{ type: 'text', right: 14, bottom: 2, style: { text: 'now', fill: theme.muted, font: `10.5px ${theme.font}` } }] : [],
    };
  }
  const labels = { type: 'category' as const, data: (data as Categories).labels, axisLabel: text, axisLine: { lineStyle: { color: theme.border } } };
  return input.kind === 'hbars' ? { ...base, grid, xAxis: values, yAxis: { ...labels, inverse: true } } : { ...base, grid, xAxis: labels, yAxis: values };
}
