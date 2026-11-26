// The points of a chart, by series: what `point` events and the snapshot carry for time charts.

/** `{t, v}`, or a candle `{t, o, h, l, c}`; `t` in ms. */
export type Point = { t: number; v?: number; o?: number; h?: number; l?: number; c?: number };
/** series name -> points, oldest first; `""` is the default series */
export type History = Record<string, Point[]>;

export interface PointEvent {
  point: Point;
  keep: number;
  /** the series; the default one when absent */
  s?: string;
  /** the point replaces the last one of its series */
  replace?: boolean;
  /** seconds: older points are dropped */
  window?: number;
}

/** A new history with the event's point added (the runtime's add_chart_point, mirrored). */
export function addPoint(h: History | undefined, ev: PointEvent, now: number): History {
  const name = ev.s ?? '';
  let points = [...(h?.[name] ?? [])];
  if (ev.replace && points.length) points[points.length - 1] = ev.point;
  else points.push(ev.point);
  if (ev.window != null) {
    const oldest = now - ev.window * 1000;
    points = [...points.slice(0, -1).filter((p) => p.t >= oldest), ...points.slice(-1)]; // never the newest
  }
  return { ...h, [name]: points.slice(-ev.keep) };
}
