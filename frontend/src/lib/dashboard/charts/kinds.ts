// Every kind of chart the Chart node draws: its data shape, its family, and its series. One row per kind
// (the backend's charts/kinds.py has the same rows); kinds of a family share their helpers.
import type { SeriesOption } from 'echarts';
import type { History } from './history';
import { withAlpha, type ChartTheme } from './theme';

export type Family = 'time' | 'categories' | 'round';

export interface Categories {
  series: Record<string, Record<string, number>>;
  labels: string[];
}

export interface Ctx {
  config: Record<string, unknown>;
  theme: ChartTheme;
  /** the name shown for the default series "" */
  defaultName: string;
}

export interface Kind {
  shape: 'time' | 'categories';
  family: Family;
  /** time kinds get the history, the others the node's data */
  series: (data: History | Categories, ctx: Ctx) => SeriesOption[];
}

const name = (s: string, ctx: Ctx) => s || ctx.defaultName;

// ---------------------------------------------------------------- over time

function timeSeries(extra: (ctx: Ctx, i: number) => Record<string, unknown>, type: 'line' | 'bar' | 'scatter' = 'line') {
  return (data: History | Categories, ctx: Ctx): SeriesOption[] =>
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

/** the pulsing halo on the newest point of the default series (today's Area look) */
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

const area = timeSeries((ctx, i) => ({ smooth: smooth(ctx), areaStyle: { color: gradient(ctx.theme.palette[i % ctx.theme.palette.length]) }, lineStyle: { width: 2.2 } }));

// ---------------------------------------------------------------- by category

function catBars(stack: boolean) {
  return (data: History | Categories, ctx: Ctx): SeriesOption[] => {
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
  return (data: History | Categories, ctx: Ctx): SeriesOption[] => {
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

function radar(data: History | Categories, ctx: Ctx): SeriesOption[] {
  const c = data as Categories;
  return [
    {
      type: 'radar',
      data: Object.entries(c.series).map(([s, values]) => ({ name: name(s, ctx), value: c.labels.map((l) => values[l] ?? 0) })),
      areaStyle: { opacity: 0.15 },
    } as SeriesOption,
  ];
}

export const KINDS: Record<string, Kind> = {
  area: { shape: 'time', family: 'time', series: (d, ctx) => [...area(d, ctx), ...halo(d as History, ctx)] },
  line: { shape: 'time', family: 'time', series: timeSeries((ctx) => ({ smooth: smooth(ctx), lineStyle: { width: 2.2 } })) },
  step: { shape: 'time', family: 'time', series: timeSeries(() => ({ step: 'end', lineStyle: { width: 2 } })) },
  'stacked-area': { shape: 'time', family: 'time', series: timeSeries((ctx, i) => ({ smooth: smooth(ctx), stack: 'total', areaStyle: { color: gradient(ctx.theme.palette[i % ctx.theme.palette.length]) } })) },
  bar: { shape: 'time', family: 'time', series: timeSeries(() => ({}), 'bar') },
  'scatter-time': { shape: 'time', family: 'time', series: timeSeries(() => ({ symbolSize: 6, showSymbol: true }), 'scatter') },

  bars: { shape: 'categories', family: 'categories', series: catBars(false) },
  hbars: { shape: 'categories', family: 'categories', series: catBars(false) },
  'grouped-bars': { shape: 'categories', family: 'categories', series: catBars(false) },
  'stacked-bars': { shape: 'categories', family: 'categories', series: catBars(true) },
  pie: { shape: 'categories', family: 'round', series: slices('70%') },
  donut: { shape: 'categories', family: 'round', series: slices(['45%', '70%']) },
  radar: { shape: 'categories', family: 'round', series: radar },
};
