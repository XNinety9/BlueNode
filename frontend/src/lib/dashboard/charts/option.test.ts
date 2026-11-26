import { describe, expect, it } from 'vitest';
import { chartOption, type ChartInput } from './option';
import { withAlpha, type ChartTheme } from './theme';

const theme: ChartTheme = {
  text: '#111',
  muted: '#777',
  border: '#ddd',
  accent: '#3b7bff',
  surface: '#fff',
  font: 'Inter',
  palette: ['#3b7bff', '#f59e0b', '#10b981'],
};

const time = (kind: string, config: Record<string, unknown> = {}, series: Record<string, number[]> = { '': [1, 2, 3] }): ChartInput => ({
  kind,
  config,
  history: Object.fromEntries(Object.entries(series).map(([k, vs]) => [k, vs.map((v, i) => ({ t: 1000 * i, v }))])),
});

const cats = (kind: string, series: Record<string, Record<string, number>> = { '': { a: 1, b: 2 } }, config: Record<string, unknown> = {}): ChartInput => ({
  kind,
  config,
  value: { shape: 'categories', data: { series, labels: [...new Set(Object.values(series).flatMap((s) => Object.keys(s)))] } },
});

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const seriesOf = (o: any) => o.series as any[];

describe('chartOption: empty and mismatched data', () => {
  it('is null without data', () => {
    expect(chartOption({ kind: 'area', config: {} }, theme)).toBeNull();
    expect(chartOption(time('area', {}, { '': [] }), theme)).toBeNull();
    expect(chartOption(cats('pie', {}), theme)).toBeNull();
  });

  it('is null for data of another shape (the Type changed)', () => {
    expect(chartOption({ ...time('pie'), kind: 'pie' }, theme)).toBeNull();
    expect(chartOption({ ...cats('bars'), kind: 'line' }, theme)).toBeNull();
  });

  it('is null for an unknown kind', () => {
    expect(chartOption(time('sundial'), theme)).toBeNull();
  });
});

describe('chartOption: over time', () => {
  it('area keeps its look: gradient, smooth, halo on the last point, "now"', () => {
    const o = chartOption(time('area'), theme)!;
    const [line, halo] = seriesOf(o);
    expect(line.type).toBe('line');
    expect(line.areaStyle.color.colorStops.map((s: { offset: number }) => s.offset)).toEqual([0, 1]);
    expect(line.smooth).toBe(true);
    expect(halo.type).toBe('effectScatter');
    expect(halo.data).toEqual([[2000, 3]]);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect(JSON.stringify((o as any).graphic)).toContain('now');
  });

  it('line has no area; smooth follows the setting', () => {
    const [line] = seriesOf(chartOption(time('line', { smooth: false }), theme)!);
    expect(line.areaStyle).toBeUndefined();
    expect(line.smooth).toBe(false);
  });

  it('step, stacked areas, bars and points', () => {
    expect(seriesOf(chartOption(time('step'), theme)!)[0].step).toBe('end');
    const stacked = seriesOf(chartOption(time('stacked-area', {}, { a: [1], b: [2] }), theme)!);
    expect(stacked.map((s) => s.stack)).toEqual(['total', 'total']);
    expect(stacked.every((s) => s.areaStyle)).toBe(true);
    expect(seriesOf(chartOption(time('bar'), theme)!)[0].type).toBe('bar');
    expect(seriesOf(chartOption(time('scatter-time'), theme)!)[0].type).toBe('scatter');
  });

  it('points are [time, value] on a time axis', () => {
    const o = chartOption(time('line'), theme)!;
    expect(seriesOf(o)[0].data).toEqual([[0, 1], [1000, 2], [2000, 3]]);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((o as any).xAxis.type).toBe('time');
  });

  it('a series per name, named; the default one takes the label', () => {
    const s = seriesOf(chartOption(time('line', { label: 'Temp' }, { '': [1], hum: [2] }), theme)!);
    expect(s.map((x) => x.name)).toEqual(['Temp', 'hum']);
  });

  it('legend: auto shows it for several series only; show and hide force it', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const legend = (i: ChartInput) => (chartOption(i, theme) as any).legend.show;
    expect(legend(time('line'))).toBe(false);
    expect(legend(time('line', {}, { a: [1], b: [2] }))).toBe(true);
    expect(legend(time('line', { legend: 'show' }))).toBe(true);
    expect(legend(time('line', { legend: 'hide' }, { a: [1], b: [2] }))).toBe(false);
  });

  it('unit and bounds of the values axis', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const y = (chartOption(time('line', { unit: '°C', y_min: '0', y_max: '40' }), theme) as any).yAxis;
    expect(y.min).toBe(0);
    expect(y.max).toBe(40);
    expect(y.axisLabel.formatter(21)).toBe('21 °C');
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((chartOption(time('line'), theme) as any).yAxis.min).toBeUndefined();
  });

  it('candles have no v: they are not drawn as lines', () => {
    const i: ChartInput = { kind: 'line', config: {}, history: { '': [{ t: 1, o: 1, h: 2, l: 0, c: 1 }] } };
    expect(chartOption(i, theme)).toBeNull(); // the empty state, not an empty line
  });
});

describe('chartOption: by category', () => {
  it('bars: labels on the x axis, one bar series per series', () => {
    const o = chartOption(cats('bars', { '2025': { a: 1, b: 2 }, '2026': { b: 3 } }), theme)!;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((o as any).xAxis.data).toEqual(['a', 'b']);
    expect(seriesOf(o).map((s) => [s.type, s.name, s.data])).toEqual([
      ['bar', '2025', [1, 2]],
      ['bar', '2026', [null, 3]],
    ]);
  });

  it('horizontal bars swap the axes', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(cats('hbars'), theme) as any;
    expect(o.yAxis.data).toEqual(['a', 'b']);
    expect(o.xAxis.type).toBe('value');
  });

  it('grouped and stacked bars', () => {
    expect(seriesOf(chartOption(cats('grouped-bars', { x: { a: 1 }, y: { a: 2 } }), theme)!).every((s) => !s.stack)).toBe(true);
    expect(seriesOf(chartOption(cats('stacked-bars', { x: { a: 1 }, y: { a: 2 } }), theme)!).map((s) => s.stack)).toEqual(['total', 'total']);
  });

  it('pie and donut draw the first series as slices', () => {
    const pie = seriesOf(chartOption(cats('pie'), theme)!)[0];
    expect(pie.type).toBe('pie');
    expect(pie.data).toEqual([{ name: 'a', value: 1 }, { name: 'b', value: 2 }]);
    expect(seriesOf(chartOption(cats('donut'), theme)!)[0].radius).toHaveLength(2);
  });

  it('radar: one axis per label, scaled to the largest value', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(cats('radar', { x: { a: 1, b: 4 } }), theme) as any;
    expect(o.radar.indicator.map((i: { name: string }) => i.name)).toEqual(['a', 'b']);
    expect(o.radar.indicator[0].max).toBeGreaterThanOrEqual(4);
    expect(o.series[0].data).toEqual([{ name: 'x', value: [1, 4] }]);
  });

  it('uses the theme', () => {
    const o = chartOption(cats('bars'), theme)!;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((o as any).color).toEqual(theme.palette);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((o as any).textStyle.fontFamily).toBe('Inter');
  });
});

describe('axes start where they should', () => {
  it('bars start at zero, lines fit their values', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const y = (i: ChartInput) => (chartOption(i, theme) as any).yAxis.scale;
    expect(y(time('line'))).toBe(true);
    expect(y(time('bar'))).toBe(false);
    expect(y(cats('bars'))).toBe(false);
    expect(y(cats('stacked-bars'))).toBe(false);
  });

  it('horizontal bars read top-down', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((chartOption(cats('hbars'), theme) as any).yAxis.inverse).toBe(true);
  });
});

describe('withAlpha', () => {
  it('works on hex, rgb and rgba colours', () => {
    expect(withAlpha('#3b7bff', 0.28)).toBe('rgba(59, 123, 255, 0.28)');
    expect(withAlpha('#abc', 0)).toBe('rgba(170, 187, 204, 0)');
    expect(withAlpha('rgb(1, 2, 3)', 0.5)).toBe('rgba(1, 2, 3, 0.5)');
    expect(withAlpha('rgba(1, 2, 3, 0.9)', 0.5)).toBe('rgba(1, 2, 3, 0.5)');
  });

  it('keeps a colour it cannot read (no invalid colour)', () => {
    expect(withAlpha('oklch(0.6 0.2 260)', 0.3)).toBe('oklch(0.6 0.2 260)');
  });
});

const val = (kind: string, shape: string, data: Record<string, unknown>, config: Record<string, unknown> = {}): ChartInput => ({ kind, config, value: { shape, data } });

describe('chartOption: lot 2', () => {
  it('scatter, bubbles and X/Y line on two value axes', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(val('scatter', 'xy', { series: { '': [[1, 2]], b: [[3, 4]] } }), theme) as any;
    expect([o.xAxis.type, o.yAxis.type]).toEqual(['value', 'value']);
    expect(o.series.map((s: { type: string; data: unknown }) => [s.type, s.data])).toEqual([['scatter', [[1, 2]]], ['scatter', [[3, 4]]]]);
    const bubble = seriesOf(chartOption(val('bubble', 'xy', { series: { '': [[1, 2, 9]] } }), theme)!)[0];
    expect(typeof bubble.symbolSize).toBe('function');
    expect(bubble.symbolSize([1, 2, 9])).toBeGreaterThan(bubble.symbolSize([1, 2, 1]));
    const line = seriesOf(chartOption(val('xy-line', 'xy', { series: { '': [[2, 1], [1, 2]] } }), theme)!)[0];
    expect(line.type).toBe('line');
    expect(line.data).toEqual([[1, 2], [2, 1]]); // sorted by x
  });

  it('heatmap: labels on both axes, cells as indexes, a colour scale', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(val('heatmap', 'grid', { cells: [['8h', 'Mon', 3], ['9h', 'Tue', 5]], xs: ['8h', '9h'], ys: ['Mon', 'Tue'] }), theme) as any;
    expect(o.xAxis.data).toEqual(['8h', '9h']);
    expect(o.yAxis.data).toEqual(['Mon', 'Tue']);
    expect(o.series[0].data).toEqual([[0, 0, 3], [1, 1, 5]]);
    expect([o.visualMap.min, o.visualMap.max]).toEqual([3, 5]);
  });

  it('calendar: one cell per day over the days it has', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(val('calendar', 'calendar', { days: { '2026-10-02': 1, '2026-11-26': 4 } }), theme) as any;
    expect(o.calendar.range).toEqual(['2026-10-01', '2026-11-30']);
    expect(o.series[0].type).toBe('heatmap');
    expect(o.series[0].coordinateSystem).toBe('calendar');
    expect(o.series[0].data).toEqual([['2026-10-02', 1], ['2026-11-26', 4]]);
  });

  it('histogram: bars of counts per range, from the streamed numbers', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(time('histogram', { bins: 2 }, { '': [0, 1, 2, 3, 4] }), theme) as any;
    expect(o.xAxis.data).toEqual(['0 – 2', '2 – 4']);
    expect(o.series[0].type).toBe('bar');
    expect(o.series[0].data).toEqual([2, 3]);
  });

  it('empty or mismatched lot-2 data is the empty state', () => {
    expect(chartOption(val('scatter', 'xy', { series: {} }), theme)).toBeNull();
    expect(chartOption(val('heatmap', 'grid', { cells: [], xs: [], ys: [] }), theme)).toBeNull();
    expect(chartOption(val('calendar', 'calendar', { days: {} }), theme)).toBeNull();
    expect(chartOption(val('calendar', 'xy', { series: { '': [[1, 1]] } }), theme)).toBeNull();
  });
});

describe('points (x, y) read well', () => {
  it('axes on the edges, with room around the points', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(val('bubble', 'xy', { series: { '': [[-5, 1, 2], [20, 4, 9]] } }), theme) as any;
    expect(o.xAxis.axisLine.onZero).toBe(false);
    expect(o.yAxis.axisLine.onZero).toBe(false);
    expect(o.xAxis.min({ min: -5, max: 20 })).toBeLessThan(-5);
    expect(o.xAxis.max({ min: -5, max: 20 })).toBeGreaterThan(20);
    expect([o.xAxis.axisLabel.showMinLabel, o.xAxis.axisLabel.showMaxLabel]).toEqual([false, false]); // not the odd bounds of the room
  });
});

describe('chartOption: lot 3', () => {
  it('box plot: one box per series, from the streamed numbers', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(time('boxplot', {}, { a: [1, 2, 3, 4, 5], b: [2, 2] }), theme) as any;
    expect(o.xAxis.data).toEqual(['a', 'b']);
    expect(o.series[0].type).toBe('boxplot');
    expect(o.series[0].data).toEqual([[1, 2, 3, 4, 5], [2, 2, 2, 2, 2]]);
  });

  it('candlesticks: open, close, low, high on a time axis', () => {
    const i: ChartInput = { kind: 'candlestick', config: {}, history: { '': [{ t: 60000, o: 5, h: 8, l: 2, c: 4 }] } };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const o = chartOption(i, theme) as any;
    expect(o.xAxis.type).toBe('time');
    expect(o.series[0].type).toBe('candlestick');
    expect(o.series[0].data).toEqual([[60000, 5, 4, 2, 8]]);
  });

  it('candlesticks without candles are the empty state', () => {
    expect(chartOption(time('candlestick'), theme)).toBeNull();
  });

  it('funnel and treemap draw the first series', () => {
    const f = seriesOf(chartOption(cats('funnel', { '': { Visits: 100, Carts: 30 } }), theme)!)[0];
    expect(f.type).toBe('funnel');
    expect(f.data).toEqual([{ name: 'Visits', value: 100 }, { name: 'Carts', value: 30 }]);
    const t = seriesOf(chartOption(cats('treemap'), theme)!)[0];
    expect(t.type).toBe('treemap');
    expect(t.data).toEqual([{ name: 'a', value: 1 }, { name: 'b', value: 2 }]);
  });

  it('sankey: nodes from the links, links as source/target', () => {
    const o = chartOption(val('sankey', 'links', { links: [{ from: 'Solar', to: 'House', value: 3 }, { from: 'Grid', to: 'House', value: 1 }] }), theme)!;
    const s = seriesOf(o)[0];
    expect(s.type).toBe('sankey');
    expect(s.data.map((n: { name: string }) => n.name)).toEqual(['Solar', 'House', 'Grid']);
    expect(s.links).toEqual([{ source: 'Solar', target: 'House', value: 3 }, { source: 'Grid', target: 'House', value: 1 }]);
    expect(chartOption(val('sankey', 'links', { links: [] }), theme)).toBeNull();
  });
});

describe('time labels and sankey colours', () => {
  it('the time axis shows seconds when points are seconds apart (ECharts picks the level)', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const f = (chartOption(time('line'), theme) as any).xAxis.axisLabel.formatter;
    expect(typeof f).toBe('object');
    expect(f.second).toContain('{ss}');
    expect(f.minute).not.toContain('{ss}');
  });

  it('sankey nodes take the theme palette', () => {
    const s = seriesOf(chartOption(val('sankey', 'links', { links: [{ from: 'A', to: 'B', value: 1 }] }), theme)!)[0];
    expect(s.data.map((n: { itemStyle: { color: string } }) => n.itemStyle.color)).toEqual([theme.palette[0], theme.palette[1]]);
  });
});
