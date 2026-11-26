// Every kind of chart the Chart node draws: its data shape, its family, its series, and what else it needs
// (axes of its own, a colour scale, a calendar). One row per kind (the backend's charts/kinds.py has the
// same rows); kinds of a family share their helpers, and option.ts adds what a family has in common.
import type { EChartsOption, SeriesOption } from 'echarts';
import type { History } from './history';
import { bins, quartiles } from './stats';
import { withAlpha, type ChartTheme } from './theme';

export type Shape = 'time' | 'categories' | 'xy' | 'grid' | 'calendar' | 'links';
export type Family = 'time' | 'categories' | 'round' | 'xy' | 'grid' | 'calendar' | 'stats' | 'links';

export interface Categories {
  series: Record<string, Record<string, number>>;
  labels: string[];
}
export interface XY {
  series: Record<string, number[][]>;
}
export interface Grid {
  cells: [string, string, number][];
  xs: string[];
  ys: string[];
}
export interface Days {
  days: Record<string, number>;
}
export interface Links {
  links: { from: string; to: string; value: number }[];
}
export type Data = History | Categories | XY | Grid | Days | Links;

export interface Ctx {
  config: Record<string, unknown>;
  theme: ChartTheme;
  /** the name shown for the default series "" */
  defaultName: string;
  /** a label style for axes */
  text: { color: string; fontFamily: string; fontSize: number };
}

export interface Kind {
  shape: Shape;
  family: Family;
  series: (data: Data, ctx: Ctx) => SeriesOption[];
  /** options of this kind only: its axes, a colour scale, a calendar… (merged over the family's) */
  extra?: (data: Data, ctx: Ctx) => EChartsOption;
  /** time kinds: draws candles {o, h, l, c}, not values {v} */
  candles?: boolean;
}

const name = (s: string, ctx: Ctx) => s || ctx.defaultName;
const colour = (ctx: Ctx, i: number) => ctx.theme.palette[i % ctx.theme.palette.length];

// ---------------------------------------------------------------- over time

function timeSeries(extra: (ctx: Ctx, i: number) => Record<string, unknown>, type: 'line' | 'bar' | 'scatter' = 'line') {
  return (data: Data, ctx: Ctx): SeriesOption[] =>
    Object.entries(data as History).map(([s, points], i) => ({
      type,
      name: name(s, ctx),
      showSymbol: false,
      data: points.filter((p) => p.v != null).map((p) => [p.t, p.v as number]),
      ...extra(ctx, i),
    })) as SeriesOption[];
}

const smooth = (ctx: Ctx) => ctx.config.smooth !== false;

function gradient(color: string) {
  return {
    type: 'linear',
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color: withAlpha(color, 0.28) },
      { offset: 1, color: withAlpha(color, 0) },
    ],
  };
}

/** the pulsing halo on the newest point of the first series (today's Area look) */
function halo(data: History, ctx: Ctx): SeriesOption[] {
  const first = Object.values(data)[0]?.filter((p) => p.v != null) ?? [];
  const last = first[first.length - 1];
  if (!last) return [];
  return [
    {
      type: 'effectScatter',
      data: [[last.t, last.v as number]],
      symbolSize: 7,
      rippleEffect: { scale: 3, brushType: 'fill' },
      itemStyle: { color: ctx.theme.accent },
      tooltip: { show: false },
      silent: true,
      z: 3,
    } as SeriesOption,
  ];
}

const area = timeSeries((ctx, i) => ({ smooth: smooth(ctx), areaStyle: { color: gradient(colour(ctx, i)) }, lineStyle: { width: 2.2 } }));

/** histogram: one bar series per series, over common ranges of every value */
function histogram(data: Data, ctx: Ctx): { labels: string[]; series: SeriesOption[] } {
  const h = data as History;
  const all = Object.values(h).flatMap((ps) => ps.filter((p) => p.v != null).map((p) => p.v as number));
  const n = typeof ctx.config.bins === 'number' ? ctx.config.bins : 10;
  const { edges } = bins(all, n);
  const round = (x: number) => Math.round(x * 100) / 100;
  const labels = edges.slice(0, -1).map((e, i) => `${round(e)} – ${round(edges[i + 1])}`);
  const series = Object.entries(h).map(([s, ps]) => {
    const vs = ps.filter((p) => p.v != null).map((p) => p.v as number);
    const counts = new Array(labels.length).fill(0);
    const lo = edges[0];
    const width = labels.length ? (edges[edges.length - 1] - lo) / labels.length : 0;
    for (const v of vs) counts[width ? Math.min(labels.length - 1, Math.floor((v - lo) / width)) : 0]++;
    return { type: 'bar', name: name(s, ctx), data: counts, barCategoryGap: '8%' } as SeriesOption;
  });
  return { labels, series };
}

/** box plot: a box per series, from every value it has */
const boxplot: Kind = {
  shape: 'time',
  family: 'stats',
  series: (data, ctx) => [
    {
      type: 'boxplot',
      name: ctx.defaultName,
      data: Object.values(data as History).map((ps) => quartiles(ps.filter((p) => p.v != null).map((p) => p.v as number)) ?? []),
      itemStyle: { color: withAlpha(ctx.theme.accent, 0.15), borderColor: ctx.theme.accent },
    } as SeriesOption,
  ],
  extra: (data, ctx) => ({
    xAxis: { type: 'category', data: Object.keys(data as History).map((s) => name(s, ctx)), axisLabel: ctx.text, axisLine: { lineStyle: { color: ctx.theme.border } } },
  }),
};

/** candlesticks: [time, open, close, low, high], ECharts' order */
const candlestick: Kind = {
  shape: 'time',
  family: 'time',
  candles: true,
  series: (data, ctx) =>
    Object.entries(data as History).map(([s, ps]) => ({
      type: 'candlestick',
      name: name(s, ctx),
      data: ps.filter((p) => p.o != null).map((p) => [p.t, p.o, p.c, p.l, p.h]),
      itemStyle: { color: '#10b981', color0: '#ef4444', borderColor: '#10b981', borderColor0: '#ef4444' },
    })) as SeriesOption[],
};

// ---------------------------------------------------------------- by category

function catBars(stack: boolean) {
  return (data: Data, ctx: Ctx): SeriesOption[] => {
    const c = data as Categories;
    return Object.entries(c.series).map(([s, values]) => ({
      type: 'bar',
      name: name(s, ctx),
      data: c.labels.map((l) => values[l] ?? null),
      ...(stack ? { stack: 'total' } : {}),
      itemStyle: { borderRadius: stack ? 0 : [3, 3, 0, 0] },
    })) as SeriesOption[];
  };
}

function slices(radius: string | string[]) {
  return (data: Data, ctx: Ctx): SeriesOption[] => {
    const c = data as Categories;
    const [s, values] = Object.entries(c.series)[0];
    return [
      {
        type: 'pie',
        name: name(s, ctx),
        radius,
        data: c.labels.filter((l) => l in values).map((l) => ({ name: l, value: values[l] })),
        label: { color: ctx.theme.text },
        itemStyle: { borderColor: ctx.theme.surface, borderWidth: 2 },
      } as SeriesOption,
    ];
  };
}

/** the first series as named values (funnel, treemap) */
function named(type: 'funnel' | 'treemap', extra: (ctx: Ctx) => Record<string, unknown>) {
  return (data: Data, ctx: Ctx): SeriesOption[] => {
    const c = data as Categories;
    const [s, values] = Object.entries(c.series)[0];
    return [{ type, name: name(s, ctx), data: c.labels.filter((l) => l in values).map((l) => ({ name: l, value: values[l] })), ...extra(ctx) } as SeriesOption];
  };
}

const radar: Kind = {
  shape: 'categories',
  family: 'round',
  series: (data, ctx) => {
    const c = data as Categories;
    return [
      {
        type: 'radar',
        data: Object.entries(c.series).map(([s, values]) => ({ name: name(s, ctx), value: c.labels.map((l) => values[l] ?? 0) })),
        areaStyle: { opacity: 0.15 },
      } as SeriesOption,
    ];
  },
  extra: (data, ctx) => {
    const c = data as Categories;
    const max = Math.max(...Object.values(c.series).flatMap((s) => Object.values(s)), 0);
    return {
      radar: {
        indicator: c.labels.map((l) => ({ name: l, max: max > 0 ? max * 1.1 : 1 })),
        axisName: { color: ctx.theme.muted },
        splitLine: { lineStyle: { color: ctx.theme.border } },
        splitArea: { show: false },
        axisLine: { lineStyle: { color: ctx.theme.border } },
      },
    };
  },
};

// ---------------------------------------------------------------- points (x, y)

function xySeries(type: 'scatter' | 'line', extra: (ctx: Ctx) => Record<string, unknown> = () => ({})) {
  return (data: Data, ctx: Ctx): SeriesOption[] =>
    Object.entries((data as XY).series).map(([s, points]) => ({
      type,
      name: name(s, ctx),
      data: type === 'line' ? [...points].sort((a, b) => a[0] - b[0]) : points,
      ...extra(ctx),
    })) as SeriesOption[];
}

function bubbleSize(data: Data) {
  const sizes = Object.values((data as XY).series).flatMap((ps) => ps.map((p) => p[2] ?? 1));
  const max = Math.max(...sizes, 1);
  return (p: number[]) => 6 + 34 * Math.sqrt(Math.max(0, p[2] ?? 1) / max);
}

// ---------------------------------------------------------------- grids

function scale(ctx: Ctx, values: number[]): EChartsOption['visualMap'] {
  return {
    min: Math.min(...values),
    max: Math.max(...values),
    calculable: true,
    orient: 'horizontal',
    left: 'center',
    bottom: 0,
    itemHeight: 120,
    itemWidth: 10,
    textStyle: ctx.text,
    inRange: { color: [withAlpha(ctx.theme.accent, 0.08), ctx.theme.accent] },
  };
}

const heatmap: Kind = {
  shape: 'grid',
  family: 'grid',
  series: (data) => {
    const g = data as Grid;
    return [
      {
        type: 'heatmap',
        data: g.cells.map(([x, y, v]) => [g.xs.indexOf(x), g.ys.indexOf(y), v]),
        itemStyle: { borderRadius: 3, borderWidth: 2, borderColor: 'transparent' },
      } as SeriesOption,
    ];
  },
  extra: (data, ctx) => {
    const g = data as Grid;
    const axis = (labels: string[]) => ({ type: 'category' as const, data: labels, axisLabel: ctx.text, axisLine: { show: false }, axisTick: { show: false }, splitArea: { show: false } });
    return {
      grid: { left: 8, right: 8, top: 8, bottom: 36, containLabel: true },
      xAxis: axis(g.xs),
      yAxis: axis(g.ys),
      visualMap: scale(ctx, g.cells.map((c) => c[2])),
      tooltip: { trigger: 'item' },
    };
  },
};

const monthEnd = (day: string) => {
  const [y, m] = day.split('-').map(Number);
  return `${day.slice(0, 7)}-${String(new Date(y, m, 0).getDate()).padStart(2, '0')}`;
};

const calendar: Kind = {
  shape: 'calendar',
  family: 'calendar',
  series: (data) => [{ type: 'heatmap', coordinateSystem: 'calendar', data: Object.entries((data as Days).days) } as SeriesOption],
  extra: (data, ctx) => {
    const days = Object.keys((data as Days).days).sort();
    return {
      calendar: {
        range: [`${days[0].slice(0, 7)}-01`, monthEnd(days[days.length - 1])],
        cellSize: ['auto', 'auto'],
        left: 36,
        right: 12,
        top: 24,
        bottom: 40,
        itemStyle: { color: 'transparent', borderColor: ctx.theme.border, borderWidth: 1 },
        splitLine: { lineStyle: { color: ctx.theme.border } },
        dayLabel: { ...ctx.text, firstDay: 1 },
        monthLabel: ctx.text,
        yearLabel: { show: false },
      },
      visualMap: scale(ctx, Object.values((data as Days).days)),
      tooltip: { trigger: 'item' },
    };
  },
};

const sankey: Kind = {
  shape: 'links',
  family: 'links',
  series: (data, ctx) => {
    const links = (data as Links).links;
    const nodes = [...new Set(links.flatMap((l) => [l.from, l.to]))];
    return [
      {
        type: 'sankey',
        data: nodes.map((n, i) => ({ name: n, itemStyle: { color: colour(ctx, i) } })),
        links: links.map((l) => ({ source: l.from, target: l.to, value: l.value })),
        left: 8,
        right: 90,
        top: 12,
        bottom: 12,
        nodeGap: 12,
        label: { color: ctx.theme.text, fontFamily: ctx.theme.font },
        lineStyle: { color: 'gradient', opacity: 0.35 },
        emphasis: { focus: 'adjacency' },
      } as SeriesOption,
    ];
  },
  extra: () => ({ tooltip: { trigger: 'item' } }),
};

export const KINDS: Record<string, Kind> = {
  area: { shape: 'time', family: 'time', series: (d, ctx) => [...area(d, ctx), ...halo(d as History, ctx)] },
  line: { shape: 'time', family: 'time', series: timeSeries((ctx) => ({ smooth: smooth(ctx), lineStyle: { width: 2.2 } })) },
  step: { shape: 'time', family: 'time', series: timeSeries(() => ({ step: 'end', lineStyle: { width: 2 } })) },
  'stacked-area': { shape: 'time', family: 'time', series: timeSeries((ctx, i) => ({ smooth: smooth(ctx), stack: 'total', areaStyle: { color: gradient(colour(ctx, i)) } })) },
  bar: { shape: 'time', family: 'time', series: timeSeries(() => ({}), 'bar') },
  'scatter-time': { shape: 'time', family: 'time', series: timeSeries(() => ({ symbolSize: 6, showSymbol: true }), 'scatter') },
  boxplot,
  candlestick,
  histogram: {
    shape: 'time',
    family: 'stats',
    series: (d, ctx) => histogram(d, ctx).series,
    extra: (d, ctx) => ({ xAxis: { type: 'category', data: histogram(d, ctx).labels, axisLabel: ctx.text, axisLine: { lineStyle: { color: ctx.theme.border } } } }),
  },

  bars: { shape: 'categories', family: 'categories', series: catBars(false) },
  hbars: { shape: 'categories', family: 'categories', series: catBars(false) },
  'grouped-bars': { shape: 'categories', family: 'categories', series: catBars(false) },
  'stacked-bars': { shape: 'categories', family: 'categories', series: catBars(true) },
  pie: { shape: 'categories', family: 'round', series: slices('70%') },
  donut: { shape: 'categories', family: 'round', series: slices(['45%', '70%']) },
  radar,
  funnel: { shape: 'categories', family: 'round', series: named('funnel', (ctx) => ({ left: '10%', width: '80%', top: 28, bottom: 8, sort: 'descending', gap: 2, label: { color: ctx.theme.text }, itemStyle: { borderColor: ctx.theme.surface, borderWidth: 1 } })) },
  treemap: { shape: 'categories', family: 'round', series: named('treemap', (ctx) => ({ roam: false, nodeClick: false, breadcrumb: { show: false }, top: 8, bottom: 8, left: 8, right: 8, label: { color: '#fff' }, itemStyle: { borderColor: ctx.theme.surface, borderWidth: 2, gapWidth: 2 } })) },

  scatter: { shape: 'xy', family: 'xy', series: xySeries('scatter', () => ({ symbolSize: 8 })) },
  bubble: { shape: 'xy', family: 'xy', series: (d, ctx) => xySeries('scatter', () => ({ symbolSize: bubbleSize(d), itemStyle: { opacity: 0.7 } }))(d, ctx) },
  'xy-line': { shape: 'xy', family: 'xy', series: xySeries('line', (ctx) => ({ smooth: smooth(ctx), showSymbol: false })) },

  heatmap,
  calendar,
  sankey,
};
