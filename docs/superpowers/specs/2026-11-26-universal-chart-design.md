# Universal Chart — design

## Intent

The dashboard **Chart** node draws one series of numbers over time, as a line, an area or bars. The user
wants it to draw as many kinds of chart as possible: time series with several series, categories (bars,
pies, radar…), X/Y points, heatmaps, statistics and flows. **One node and one widget for every kind**:
adding a chart type must not mean adding a widget or a node. Each type is one entry in a table, on each
side.

Who it serves: someone building a home dashboard, who already has the data in a flow (sensors,
energy counters, a daily total) and wants it drawn without writing a Custom widget.

## Goals

- One node, `ui-chart`, with a **Type** setting. The editor shows only the settings of the chosen type.
- One frontend widget, drawn by **Apache ECharts**. A chart type is a row in a table that maps the
  node's data to ECharts series options.
- One backend model. A type belongs to a **data shape**; the shape decides how messages are read and
  kept. Types of the same shape share all their code.
- Every chart that exists today keeps working: same config, same `ui.append` for Studio nodes. Its
  **Type** is now respected (the user's choice): today the widget ignores it and draws every chart as
  a smooth area, so a saved `line` becomes a line and a saved `bar` becomes bars. `area`, the default,
  keeps today's look, redone in ECharts: the accent gradient, the pulsing halo on the last point and
  "now" under the axis.
- The three lots below, each one with unit tests, checks in the test project and its README lines.

## Non-goals

- Gauges: the Gauge node stays as it is.
- Zoom, pan and selection that send messages back into the flow. Hover tooltips and a legend that
  hides a series are enough.
- Charts drawn from a database or from files. The data comes from messages only.
- 3D charts and maps.

## Anti-goals

- One Svelte component, or one node class, per chart type.
- ECharts in the editor's first load. It is loaded only when a dashboard page shows a chart.
- A chart that stops a flow. A bad message is an error that a Catch node gets, never a crash, and
  a chart never keeps more than its limits in memory.

## Constraints

- Values reach the dashboard by the runtime's events: `value` (the whole widget value) and `point`
  (one more point of a time series). Today `point` carries `{t, v}` and the snapshot carries
  `series: {node: [{t, v}]}`.
- `self.ui.append(value, keep)` is public: Studio nodes with `widget = "chart"` use it, and the
  Studio worker fakes it (`studio/worker.py`). It must keep working.
- The Node-RED importer maps `ui_chart` to `ui-chart` (`importers/nodered.py`, `_ui_chart`).
- Config forms come from the Pydantic schema. `show_if(kind=[…])` hides fields per type.
- The desktop app is offline: ECharts is bundled, never fetched from a CDN.
- Theme: colours come from the app's CSS variables, light and dark.

## Approaches

1. **One node, one widget, a table per side (chosen).** The backend has one Chart node and a small
   `charts` package: one *shape* class per data shape, which reads messages and keeps the data, and a
   table from type to shape. The frontend has one `ChartWidget` that loads ECharts, and one pure
   function `chartOption(kind, data, config, theme)` built from a table of types. Adding a type is a
   row on each side, plus a shape when the data has a new form.
2. **One node per family** (Time chart, Category chart…). The data rules are simpler per node, but the
   user asked for a single node, and the palette gets five nodes doing one job.
3. **Hand-made SVG, extended.** No dependency, but sankey, calendar, candlesticks and box plots by hand
   is weeks of work, and every type would bring its own drawing code. That is what the user does not
   want.

## Design

### Types and shapes

| Lot | Shape | Types (`kind`) | Input |
|---|---|---|---|
| 1 | `time` | `line`, `step`, `area`, `stacked-area`, `bar` (in time), `scatter-time` | a number; or `{series: number}`; or a number with `msg.topic` as the series |
| 1 | `categories` | `bars`, `hbars`, `grouped-bars`, `stacked-bars`, `pie`, `donut`, `radar` | `{label: number}` (one series) or `{series: {label: number}}`; replaces the chart |
| 2 | `xy` | `scatter`, `bubble`, `xy-line` | `{x, y}` (and `size`) appends a point, with `msg.topic` as the series; `[[x, y(, size)], …]` replaces the series |
| 2 | `grid` | `heatmap` | `{x, y, value}` sets a cell; `[{x, y, value}, …]` replaces all |
| 2 | `calendar` | `calendar` | `{"2026-11-26": 12.4, …}` merges days; `topic` a date and `payload` a number sets one |
| 2 | `time` (derived) | `histogram` | numbers, as for `time`; the widget counts them into bins |
| 3 | `time` (derived) | `boxplot` | numbers, as for `time`; min, quartiles and max per series |
| 3 | `time` (aggregated) | `candlestick` | numbers, as for `time`; open, high, low and close per period |
| 3 | `links` | `sankey` | `[{from, to, value}, …]` replaces all; `{from, to, value}` sets one link |
| 3 | `categories` | `funnel`, `treemap` | as for categories, one series |

A single table, `KINDS`, gives each `kind` its shape and its options. The kinds of today keep their
names: `line`, `area` and `bar` are time kinds, so saved flows load unchanged.

For every shape: `msg.reset` set to true clears the chart. A `payload` in Node-RED's form
(`[{series: [...], data: [[...]], labels: [...]}]`) replaces the data of a `time` or `categories` chart.

### Backend

- `bluenode/charts/` (a new package):
  - `shapes.py`: one class per shape, `TimeShape`, `CategoryShape`, `XYShape`, `GridShape`,
    `CalendarShape` and `LinkShape`. Each class has `read(msg) -> Update` (raises `ValueError` with a
    useful text on bad input), `apply(update)`, `prune(now)`, `snapshot() -> dict`, and
    `to_disk()` / `from_disk()`.
  - `kinds.py`: `KINDS = {kind: Kind(shape, family, lot)}`.
  - Limits: 1000 points per series and 20 series per chart; 500 categories; 10 000 heatmap cells;
    3660 calendar days; 500 links. A message going over a limit drops the oldest data (time and xy)
    or is refused with an error (the others).
- `UiChart` stays in `nodes/dashboard.py`. It holds one shape for its kind, and its config grows
  (each field with `show_if` for the kinds it applies to):
  - **Type** (`kind`): the kinds above, labelled.
  - **Points kept** (time and xy kinds): the field of today.
  - **Window** (time kinds): `points` (default, as today) or a duration in seconds or minutes.
  - **Aggregate** (time kinds): `none` (default), or `avg`, `min`, `max`, `sum` per **Period**.
  - **Period** (seconds, shown when Aggregate is not `none`, and for candlestick, which always
    aggregates; default 60). The current period is drawn as it fills: each message updates its point,
    and the next period starts a new one.
  - **Unit**, **Y min**, **Y max** (empty: automatic), **Legend** (on by default when there are
    several series), **Smooth** (line and area; on by default, as today), **Bins** (histogram;
    default 10).
  - **Keep after restart** (all kinds; off by default): the data goes to `data_dir("charts")`, one
    JSON file per node, written at most every 5 seconds and when the node stops; it is read back when
    the node starts, so it survives a redeploy (a change of label, unit…) as well as a restart. A file
    of another shape (the Type changed to another family) is deleted, not converted. Without it,
    a redeploy of the node clears its chart, as today.
- How the data reaches the dashboard:
  - **Time kinds stream.** `ui.append(value, keep, series=None, *, replace=False, window=None)` emits
    `point` with a series name (`s`, omitted for the default series, so Studio nodes stay as they are),
    `replace` (the point replaces the last one of its series: the period being aggregated) and
    `window` (seconds; points older than that are dropped). A candlestick point is
    `{t, o, h, l, c}` instead of `{t, v}`. The runtime keeps `widget_series` as
    `node -> {series -> [points]}`, and the snapshot sends it in that form; `"" ` is the default series.
  - **Limits per series.** **Points kept** (and `keep`) count per series; with a window by duration,
    **Points kept** still caps each series (both apply). A 21st series is refused: an error that a
    Catch node gets, the yellow status says "20 series at most".
  - **Other kinds send a value.** After each change the node calls `ui.set({"shape": …, "data": …})`
    with the whole data. A grid or a calendar can be large: this is sent at most 4 times a second.
- Status: today's yellow status on a payload that is not a number stays for time kinds. For the other
  kinds, a bad payload is an error (`ValueError`) that a Catch node gets.
- Node-RED import: `chartType` `line`, `bar`, `horizontalBar`, `pie`, `polar-area` (drawn as `donut`),
  `radar` map to kinds; `removeOlder` × `removeOlderUnit` becomes a window by duration, and
  `removeOlderPoints` becomes **Points kept**. The warnings for the types we now support go away.
- The help docstring documents every kind, by shape, in the built-in format.

### Frontend

- `package.json`: `echarts` (5.x), imported with `echarts/core` and only the chart types and components
  used, so the bundle only grows by what is drawn.
- `ChartWidget.svelte` stays the only chart component. It loads `echarts` by a dynamic import the first
  time it is mounted (a spinner until then), creates one ECharts instance, and redraws on data, size and
  theme changes.
- `lib/dashboard/charts/`:
  - `kinds.ts`: `KINDS` mirrors the backend table: for each kind, its shape and a `series(data, cfg)`
    function. Families share helpers: one for time kinds (line, step, area, stacked, bar, scatter differ
    in a few series options), one for category kinds, and so on.
  - `option.ts`: `chartOption(kind, data, config, theme)` builds the ECharts option: the axes or no axes
    by family, the legend, the tooltip, the theme's colours and font, then `KINDS[kind].series(...)`.
    It is pure: unit-tested without a DOM.
  - `stats.ts`: histogram bins, box plot quartiles (pure functions, tested).
  - `theme.ts`: reads the CSS variables (`--accent`, `--text`, `--muted`, `--border`, the font) into an
    ECharts theme; a palette of 8 series colours that reads in light and dark.
- `live.svelte.ts`: `history` becomes `nodeId -> {series name -> points}`. The `point` event adds to the
  series `s` (or the default series).
- Default size on the dashboard: as today for time kinds, 4 × 4 for the round ones (pie, donut, radar)
  and 6 × 4 for heatmap, calendar and sankey.

### Lots

1. **Base**: the ECharts widget, the shapes `time` and `categories`, the time kinds of the table, the
   category kinds `bars`, `hbars`, `grouped-bars`, `stacked-bars`, `pie`, `donut`, `radar`, the window,
   aggregation, unit, Y min and max, legend, smooth, the Node-RED import, compatibility.
2. `xy`, `grid`, `calendar` shapes and their kinds; `histogram`.
3. `boxplot`, `candlestick`, `links` (sankey), `funnel`, `treemap`; **Keep after restart**.

Each lot ends with the backend tests of `tests/README.md`'s checklist, the frontend tests of
`option.ts` and `stats.ts`, checks in the test project (`cases.py`: a family "Charts"), a README update,
and screenshots of every kind in both themes.

## Left to the builder

- The labels of the kinds in the editor, and the order of the Type choices.
- The exact ECharts options per kind, as long as each kind is one row of `KINDS`.
- How the spinner looks while ECharts loads.
