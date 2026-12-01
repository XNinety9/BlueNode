// The ECharts option of a chart: from its kind, its data and its settings, in the app's theme. Pure, so
// every kind is tested without a browser; ChartWidget.svelte only draws what this returns.
import type { EChartsOption } from 'echarts';
import type { History } from './history';
import { KINDS, type Categories, type Ctx, type Data, type Days, type Grid, type Kind, type Links, type Shape, type XY } from './kinds';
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

/** time labels per level: ECharts picks the level from the span shown (seconds apart → seconds) */
const TIME_LABELS = { year: '{yyyy}', month: '{MMM}', day: '{d} {MMM}', hour: '{HH}:{mm}', minute: '{HH}:{mm}', second: '{HH}:{mm}:{ss}', millisecond: '{HH}:{mm}:{ss}' };

/** whether a chart's data of this shape has something to draw */
const HAS_DATA: Record<Shape, (d: Data, kind: Kind) => boolean> = {
  time: (d, kind) => Object.values(d as History).some((ps) => ps.some((p) => (kind.candles ? p.o : p.v) != null)),
  categories: (d) => !!(d as Categories).labels?.length && Object.keys((d as Categories).series ?? {}).length > 0,
  xy: (d) => Object.values((d as XY).series ?? {}).some((ps) => ps.length > 0),
  grid: (d) => !!(d as Grid).cells?.length,
  calendar: (d) => Object.keys((d as Days).days ?? {}).length > 0,
  links: (d) => !!(d as Links).links?.length,
};

/** The data of the chart, when it has some of its kind's shape; null for an empty or mismatched chart. */
function dataOf(input: ChartInput, kind: Kind): Data | null {
  const shape = kind.shape;
  const d = shape === 'time' ? input.history : input.value?.shape === shape ? input.value.data : undefined;
  return d && HAS_DATA[shape](d as Data, kind) ? (d as Data) : null;
}

export function chartOption(input: ChartInput, theme: ChartTheme): EChartsOption | null {
  const kind = KINDS[input.kind];
  if (!kind) return null;
  const data = dataOf(input, kind);
  if (!data) return null;
  const cfg = input.config;
  const text = { color: theme.muted, fontFamily: theme.font, fontSize: 10.5 };
  const ctx: Ctx = { config: cfg, theme, defaultName: (cfg.label as string) || 'Value', text };
  const series = kind.series(data, ctx);
  const named = series.filter((s) => s.type !== 'effectScatter').length;
  const auto = kind.family === 'round' && input.kind !== 'radar' ? true : named > 1;
  const legendable = !['grid', 'calendar', 'links'].includes(kind.family) && !['treemap'].includes(input.kind);
  const legend = cfg.legend === 'show' || (cfg.legend !== 'hide' && auto && legendable);
  const unit = typeof cfg.unit === 'string' && cfg.unit ? ` ${cfg.unit}` : '';

  const base: EChartsOption = {
    color: theme.palette,
    textStyle: { fontFamily: theme.font, color: theme.text },
    animationDuration: 300,
    legend: { show: legend, top: 0, textStyle: { color: theme.text }, icon: 'roundRect', itemWidth: 10, itemHeight: 10 },
    tooltip: {
      trigger: ['round', 'xy', 'links'].includes(kind.family) || input.kind === 'boxplot' ? 'item' : 'axis',
      backgroundColor: theme.surface,
      borderColor: theme.border,
      textStyle: { color: theme.text, fontFamily: theme.font },
      valueFormatter: (v) => `${typeof v === 'number' ? Math.round(v * 100) / 100 : v}${unit}`,
    },
    series,
  };
  const own = kind.extra?.(data, ctx) ?? {};
  if (['round', 'grid', 'calendar', 'links'].includes(kind.family)) {
    return { ...base, ...own, tooltip: { ...(base.tooltip as object), ...(own.tooltip as object) } };
  }

  // the families drawn on two axes: time, categories, points, statistics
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
  const axes: EChartsOption = {};
  if (kind.family === 'time') {
    axes.xAxis = { type: 'time', axisLabel: { ...text, formatter: TIME_LABELS, hideOverlap: true }, axisLine: { lineStyle: { color: theme.border } }, splitLine: { show: false } };
    axes.yAxis = values;
    axes.graphic = input.kind === 'area' ? [{ type: 'text', right: 14, bottom: 2, style: { text: 'now', fill: theme.muted, font: `10.5px ${theme.font}` } }] : [];
  } else if (kind.family === 'xy') {
    // axes on the edges (not through zero), and 8 % of room so points and bubbles are not cut; the bounds
    // of that room are odd numbers: their labels are hidden
    const room = (side: -1 | 1) => (v: { min: number; max: number }) => {
      const r = (v.max - v.min || Math.abs(v.max) || 1) * 0.08;
      return Math.round((side < 0 ? v.min - r : v.max + r) * 100) / 100;
    };
    const edge = { onZero: false, lineStyle: { color: theme.border } };
    const inner = { ...text, showMinLabel: false, showMaxLabel: false };
    axes.xAxis = { type: 'value', min: room(-1), max: room(1), axisLabel: inner, axisLine: edge, splitLine: { lineStyle: { color: theme.border, type: 'dashed' } } };
    axes.yAxis = {
      ...values,
      min: values.min ?? room(-1),
      max: values.max ?? room(1),
      axisLine: edge,
      axisLabel: { ...values.axisLabel, showMinLabel: values.min != null, showMaxLabel: values.max != null },
    };
  } else if (kind.family === 'stats') {
    axes.yAxis = { ...values, scale: false, axisLabel: text };
  } else {
    const labels = { type: 'category' as const, data: (data as Categories).labels, axisLabel: text, axisLine: { lineStyle: { color: theme.border } } };
    if (input.kind === 'hbars') Object.assign(axes, { xAxis: values, yAxis: { ...labels, inverse: true } });
    else Object.assign(axes, { xAxis: labels, yAxis: values });
  }
  return { ...base, grid, ...axes, ...own };
}
