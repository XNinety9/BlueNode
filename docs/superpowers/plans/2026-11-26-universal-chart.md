# Universal Chart Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One `ui-chart` node and one ECharts widget drawing every chart kind of the spec, each kind a row in a table on each side.

**Architecture:** Backend: a `bluenode/charts/` package with one *shape* class per data form (time, categories, xy, grid, calendar, links) and a `KINDS` table from kind to shape; `UiChart` holds one shape. Time kinds stream points through an extended `point` event; the other kinds send their whole data as the widget value. Frontend: `ChartWidget.svelte` lazy-loads ECharts and draws `chartOption(kind, data, config, theme)`, a pure function built from a `KINDS` table.

**Tech Stack:** Python 3.13, Pydantic, FastAPI runtime events; Svelte 5, TypeScript, Vitest, Apache ECharts 5.

**Spec:** `docs/superpowers/specs/2026-11-26-universal-chart-design.md`

## Global Constraints

- One node (`ui-chart`), one widget component (`ChartWidget.svelte`): no node class or Svelte component per kind.
- `echarts` 5.x, imported through `echarts/core` with only the charts and components used, loaded by a dynamic `import()` from `ChartWidget.svelte` only.
- Limits: 1000 points per series, 20 series per chart, 500 categories, 10 000 heatmap cells, 3660 calendar days, 500 links.
- Value updates of non-time kinds: at most 4 per second per node, the last state always sent.
- `WidgetHandle.append(value, keep)` keeps working unchanged for Studio nodes (default series `""`).
- Saved flows with `kind` `line` / `area` / `bar` load unchanged; the Type is now respected; `area` keeps today's look (accent gradient, pulsing halo on the last point, "now" under the axis).
- Colours come from the app's CSS variables, in light and dark themes.
- Node help in the built-in format (`tests/test_help.py`); tests per `backend/tests/README.md`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Numeric text (`"21.5"`) is a number for time kinds; `NaN`, `Infinity`, booleans and other text get the yellow status, as today — Task 3.
- A burst of messages faster than 4 per second ends with the last state on the dashboard (the throttle sends a trailing update) — Task 3.
- A non-string or empty `msg.topic` goes to the default series, never a series named `"None"` or `"3"` — Task 2.
- Changing a chart's Type to another shape and redeploying: the widget gets data of the new shape and never draws or crashes on the old one — Tasks 1 and 5.
- A chart with no data, or one point, shows an empty state, not an ECharts error — Task 5.
- A persisted chart file that is unreadable starts the chart empty and logs a warning — Task 10.

---

## Lot 1

### Task 1: Points with series, replace and window

**Files:**
- Modify: `backend/src/bluenode/runtime.py` (`widget_series`, `append_widget_point`, `snapshot`)
- Modify: `backend/src/bluenode/node.py` (`WidgetHandle.append`)
- Modify: `backend/src/bluenode/testing.py` (`FakeRuntime.append_widget_point`, `widget_series`)
- Modify: `backend/src/bluenode/studio/worker.py` (fake `append_widget_point`)
- Create: `frontend/src/lib/dashboard/charts/history.ts`, `history.test.ts`
- Modify: `frontend/src/lib/stores/live.svelte.ts` (`history`, `snapshot`, `point`)
- Test: `backend/tests/test_chart_points.py`

**Interfaces:**
- Produces (backend): `Runtime.widget_series: dict[str, dict[str, list[dict[str, float]]]]` (node → series → points; default series `""`).
  `Runtime.append_widget_point(node_id: str, point: float | dict[str, float], keep: int = 50, series: str = "", *, replace: bool = False, window: float | None = None) -> None` — a float becomes `{"t": now_ms, "v": value}`; a dict (`{t, o, h, l, c}` or `{t, v}`) is used as is, with `t` added when missing. `replace` swaps the series' last point; `window` (s) drops points older than `now - window`; then `keep` cuts each series. Emits `{"t": "point", "node", "point", "keep", "s"?, "replace"?, "window"?}` (`s` omitted for `""`, `replace`/`window` omitted when false/None).
  `WidgetHandle.append(value: float | dict, keep: int = 50, series: str | None = None, *, replace: bool = False, window: float | None = None) -> None`.
  Snapshot: `"series": {node: {series: [points]}}`.
- Produces (frontend): `type Point = { t: number; v?: number; o?: number; h?: number; l?: number; c?: number }`, `type History = Record<string, Point[]>`, `addPoint(h: History | undefined, ev: { point: Point; keep: number; s?: string; replace?: boolean; window?: number }, now: number): History` (pure, returns a new object). `live.history: SvelteMap<string, History>`.

- [ ] **Step 1: Write the failing backend tests** in `test_chart_points.py`: `test_default_series_and_event_shape` (append 1.0 → `widget_series["n"] == {"": [{"t": ANY, "v": 1.0}]}`, event has no `s`), `test_named_series_kept_apart_and_keep_per_series` (keep=2, three points in "a", one in "b" → 2 and 1), `test_replace_swaps_the_last_point`, `test_window_drops_old_points` (monkeypatch `time.time`), `test_candle_point_kept_as_given`, `test_snapshot_series_by_series`, `test_studio_style_append_still_works` (`node.ui.append(3, keep=5)` on a NodeHarness).
- [ ] **Step 2: Run** `cd backend && uv run pytest tests/test_chart_points.py -q` — expect failures.
- [ ] **Step 3: Implement** the runtime, `WidgetHandle`, `FakeRuntime` and Studio worker changes (worker records `{"kind": "point", "value", "series"}`).
- [ ] **Step 4: Write `history.test.ts`**: default series, named series, keep per series, replace, window drop with a given `now`, input not mutated.
- [ ] **Step 5: Implement `history.ts`** and use it in `live.svelte.ts` (`snapshot` loads the new form; `point` calls `addPoint`). Update the `snapshot` event type.
- [ ] **Step 6: Run** `cd backend && uv run pytest -q tests/test_chart_points.py tests/nodes/test_dashboard.py tests/studio` and `cd frontend && npx vitest run src/lib/dashboard/charts && npm run check` — all pass (`ChartWidget.svelte` reads `history.get(id)?.[""] ?? []` until Task 5).
- [ ] **Step 7: Commit** "Charts: points by series, replacing the last one, kept within a window".

### Task 2: Shapes `time` and `categories`, the kinds table

**Files:**
- Create: `backend/src/bluenode/charts/__init__.py`, `charts/kinds.py`, `charts/shapes.py`
- Test: `backend/tests/charts/test_kinds.py`, `test_time_shape.py`, `test_category_shape.py`

**Interfaces:**
- Produces: `Kind(shape: str, family: str, lot: int, label: str)`; `KINDS: dict[str, Kind]` with every kind of the spec's table (lots 1–3; order = editor order; `line`, `area`, `bar` among the time kinds). `SHAPES: dict[str, type[Shape]]`.
- `class Shape` (base): `name: ClassVar[str]`; `__init__(self, opts: ChartOpts)`; `read(self, msg: Msg) -> None` (applies the message, raises `ValueError` with a useful text); `reset(self) -> None`; `snapshot(self) -> dict[str, Any]`; `to_disk(self) -> dict[str, Any]`; `from_disk(self, data: dict[str, Any]) -> None`; `streams: ClassVar[bool]` (True only for `TimeShape`).
- `ChartOpts` (dataclass): `keep: int`, `window: float | None`, `aggregate: str` (`none|avg|min|max|sum`), `period: float`, `candle: bool`, `append: Callable[..., None]` (the node's `ui.append`; only `TimeShape` uses it).
- `TimeShape.read`: number / numeric text → series `""`, or `msg.topic` when it is a non-empty str; `{name: number}` → one point per series; Node-RED array form → replaces all; aggregation keeps the current bucket and calls `append(..., replace=True)` while the period lasts; `candle` sends `{t, o, h, l, c}`. Raises `NotANumber(ValueError)` for a payload that is not a number (the node turns it into the yellow status). A 21st series raises `ValueError("20 series at most")`.
- `CategoryShape.read`: `{label: number}` → series `""`; `{series: {label: number}}`; Node-RED array form; replaces all. `snapshot() == {"series": {name: {label: value}}, "labels": [ordered labels]}`. More than 500 labels → `ValueError`.

- [ ] **Step 1: Write failing tests**: every `KINDS` entry has a shape in `SHAPES`; `line/area/bar` are time kinds; time: number, numeric text, topic series, non-string topic → `""`, object of series, `NotANumber` for `"warm"`, `nan`, `True`; 21st series refused; aggregation avg/min/max/sum over a period with replace then a new point (fake clock); candle OHLC; Node-RED array replaces; categories: single, multi, Node-RED form, ordered labels, 501 labels refused, non-number value refused; `to_disk`/`from_disk` round trip for both.
- [ ] **Step 2: Run** `uv run pytest tests/charts -q` — expect failures.
- [ ] **Step 3: Implement** `kinds.py` and `shapes.py` (time and categories only; other shapes come in Tasks 7 and 9).
- [ ] **Step 4: Run** the tests — pass.
- [ ] **Step 5: Commit** "Charts: the kinds table and the time and category shapes".

### Task 3: The `ui-chart` node on shapes

**Files:**
- Modify: `backend/src/bluenode/nodes/dashboard.py` (`UiChart`)
- Test: `backend/tests/nodes/test_chart.py`; adjust `backend/tests/nodes/test_dashboard.py` where `UiChart` is asserted

**Interfaces:**
- Consumes: `KINDS`, `SHAPES`, `ChartOpts`, `NotANumber` (Task 2); `WidgetHandle.append` (Task 1).
- Produces: `UiChart.Config` fields: `group`, `label` (default `History`), `kind` (Literal of `KINDS`, default `area`, `enumLabels` from `Kind.label`), `points` (2–1000, default 40, `show_if` time and xy kinds), `window` (`points|duration`, default `points`), `window_s` (seconds > 0, default 3600, shown when `window=duration`), `aggregate` (`none|avg|min|max|sum`), `period` (s > 0, default 60), `unit` (str), `y_min` / `y_max` (str, empty = automatic, numeric when set), `legend` (`auto|show|hide`), `smooth` (bool, default True), `bins` (2–100, default 10, histogram), `persist` (bool, default False, title "Keep after restart"). Widget value for non-time kinds: `{"shape": str, "data": dict}`; for time kinds the node sets `{"shape": "time"}` once at start.

- [ ] **Step 1: Write failing tests** (checklist of `tests/README.md`): metadata (outputs 0, widget `chart`); every field has a title and a default; invalid `kind`, `points=1`, `y_min="abc"` refused; time kind streams (points in `rt.widget_series`), yellow status on `"warm"` cleared by the next number; category kind sets `{"shape": "categories", "data": …}`; a bad category payload raises `ValueError`; `msg.reset` clears both shapes; throttle: 10 category messages in 0.1 s → last value equals the last message (fake clock or a short sleep); window/aggregate options reach `TimeShape`; help documents every field.
- [ ] **Step 2: Run** `uv run pytest tests/nodes/test_chart.py tests/test_help.py -q` — failures.
- [ ] **Step 3: Implement** `UiChart` (`on_start` builds the shape from `KINDS[kind].shape`, `on_message` → `shape.read`, throttled `ui.set` with a trailing timer via `create_task`, cancelled on stop) and its docstring listing the kinds by shape.
- [ ] **Step 4: Run** the whole backend suite `uv run pytest -q` — pass (fuzz included).
- [ ] **Step 5: Commit** "Chart: one node for every kind, settings shown per kind".

### Task 4: Node-RED import

**Files:**
- Modify: `backend/src/bluenode/importers/nodered.py` (`_ui_chart`)
- Test: `backend/tests/importers/test_nodered.py` (the `test_ui_chart_*` tests)

- [ ] **Step 1: Update tests**: `chartType` `line→line`, `bar→bar` (time bars, as today), `horizontalBar→hbars`, `pie→pie`, `polar-area→donut`, `radar→radar`, unknown → `line` with a warning; `removeOlder`×`removeOlderUnit` → `window="duration"`, `window_s`; `removeOlderPoints` → `points`; no warning for the supported types.
- [ ] **Step 2: Run, implement, run** `uv run pytest tests/importers -q` — pass.
- [ ] **Step 3: Commit** "Import: Node-RED charts keep their type and their time window".

### Task 5: The ECharts widget

**Files:**
- Modify: `frontend/package.json` (`echarts` 5.x)
- Create: `frontend/src/lib/dashboard/charts/theme.ts`, `option.ts`, `kinds.ts`, `option.test.ts`
- Modify: `frontend/src/lib/dashboard/widgets/ChartWidget.svelte` (rewrite)
- Modify: `frontend/src/lib/stores/dashboard.svelte.ts` (`place`: default size by kind)

**Interfaces:**
- Consumes: `History`, `Point` (Task 1); widget value `{shape, data}` (Task 3).
- Produces: `type ChartTheme = { text: string; muted: string; border: string; accent: string; font: string; palette: string[] }`; `readTheme(el?: Element): ChartTheme`; `type ChartInput = { kind: string; config: Record<string, unknown>; history?: History; value?: { shape: string; data: Record<string, unknown> } }`; `chartOption(input: ChartInput, theme: ChartTheme): EChartsOption | null` (null = empty state); `KINDS: Record<string, { shape: string; family: 'time' | 'categories' | 'round' | 'xy' | 'grid' | 'calendar' | 'links'; series: (input: ChartInput, theme: ChartTheme) => SeriesOption[] }>`; `place(id: string, type: string, config?: Record<string, unknown>)` sizes: time kinds as today (6×3), `pie`/`donut`/`radar`/`funnel` 4×4, `heatmap`/`calendar`/`sankey`/`treemap` 6×4.

- [ ] **Step 1: Write `option.test.ts`**: `null` for no data and for data of another shape (kind `pie` with a time history); `area` → one line series with `areaStyle` gradient and a `markPoint`/effect for the last point, x axis label "now" at the end; `line` → no `areaStyle`; `step` → `step: 'end'`; `stacked-area` → `stack`; `bar` → bar series on a time axis; two series → legend shown when `legend` is `auto`; `unit` in the y axis label; `y_min` / `y_max` set; `pie`/`donut` (radius) / `radar` / `bars` / `hbars` (axes swapped) / `grouped-bars` / `stacked-bars` from a categories value; theme colours used.
- [ ] **Step 2: Run** `npx vitest run src/lib/dashboard/charts` — failures.
- [ ] **Step 3: Implement** `theme.ts`, `kinds.ts` (lot-1 kinds; families share helpers), `option.ts`.
- [ ] **Step 4: Rewrite `ChartWidget.svelte`**: dynamic `import()` of a local `echarts.ts` that registers the needed charts/components with `echarts/core`; one instance per widget; `setOption(..., { notMerge: true })` on data, kind, config or theme change; `resize()` on size change; dispose on destroy; an empty state text when `chartOption` returns null; a small spinner while loading.
- [ ] **Step 5: Run** `npm run check && npx vitest run && npm run build` — pass; check the build output puts ECharts in its own chunk.
- [ ] **Step 6: Commit** "Chart widget: drawn by ECharts, every kind from one table".

### Task 6: Lot 1 in the test project, README, screenshots

**Files:**
- Modify: `backend/scripts/node_tests/cases.py` (family `CHARTS`, "Charts"), `build.py` (`WIDGET_TYPES`/`WIDGET_SIZE` keyed by node type, plus a size per chart kind)
- Regenerate: `examples/tests/`
- Modify: `README.md` (Dashboard section: Chart kinds and inputs)

- [ ] **Step 1: Add cases** checked through Status / Complete / Catch nodes: time number streams (complete), text → yellow status `payload is not a number`, categories object accepted (complete), bad categories payload caught (`error.source.type == "ui-chart"`), `reset` accepted, aggregate per period (complete). Each chart node on the Widgets page.
- [ ] **Step 2: Run** `uv run python scripts/node_tests/build.py && uv run pytest tests/test_example_tests.py -q` — pass.
- [ ] **Step 3: README**: the kinds by input form, with one input example per form; the settings.
- [ ] **Step 4: Screenshots** of every lot-1 kind in light and dark (headless Chromium on a scratch copy of the test project, `#/dashboard?page=Widgets&kiosk`); look at them and fix what is off.
- [ ] **Step 5: Commit** "Test project and README: the Chart kinds of lot 1".

## Lot 2

### Task 7: Shapes `xy`, `grid`, `calendar`; histogram

**Files:**
- Modify: `backend/src/bluenode/charts/shapes.py` (`XYShape`, `GridShape`, `CalendarShape`)
- Modify: `frontend/src/lib/dashboard/charts/kinds.ts`, `option.ts`; Create: `stats.ts`, `stats.test.ts`
- Test: `backend/tests/charts/test_xy_shape.py`, `test_grid_shape.py`, `test_calendar_shape.py`; `option.test.ts`

**Interfaces:**
- `XYShape` snapshot: `{"series": {name: [[x, y] | [x, y, size]]}}`; `{x, y, size?}` appends (series from `msg.topic`), a list replaces the series; per-series `keep`.
- `GridShape` snapshot: `{"cells": [[x, y, value]], "xs": [...], "ys": [...]}` (labels in first-seen order); `{x, y, value}` sets, a list replaces; over 10 000 cells → `ValueError`.
- `CalendarShape` snapshot: `{"days": {"YYYY-MM-DD": number}}`; an object merges, `topic` a date + number sets one; real dates only (`datetime.date.fromisoformat`); over 3660 days drops the oldest.
- `histogram` is a time kind; `stats.ts`: `bins(values: number[], n: number): { edges: number[]; counts: number[] }`.

- [ ] **Step 1: Failing tests** for each shape (append/replace, limits, bad input errors, round trip to disk) and for `bins` (equal width, all-equal values in one bin, empty input).
- [ ] **Step 2: Implement** the shapes and their kinds (`scatter`, `bubble`, `xy-line`, `heatmap` with a visualMap, `calendar` with ECharts calendar coordinates over the months present, `histogram`).
- [ ] **Step 3: Run** `uv run pytest tests/charts tests/nodes/test_chart.py -q` and `npx vitest run && npm run check` — pass.
- [ ] **Step 4: Commit** "Charts: X/Y points, heatmap, calendar and histogram".

### Task 8: Lot 2 in the test project, README, screenshots

Same steps as Task 6 for the lot-2 kinds (an xy point, a grid cell, a calendar day, a bad date caught, histogram numbers). Commit "Test project and README: the Chart kinds of lot 2".

## Lot 3

### Task 9: Box plot, candlestick, sankey, funnel, treemap

**Files:**
- Modify: `backend/src/bluenode/charts/shapes.py` (`LinkShape`)
- Modify: `frontend/src/lib/dashboard/charts/kinds.ts`, `option.ts`, `stats.ts`
- Test: `backend/tests/charts/test_link_shape.py`; `option.test.ts`, `stats.test.ts`

**Interfaces:**
- `LinkShape` snapshot: `{"links": [{"from", "to", "value"}]}`; a list replaces, one object sets the link of that pair; a link to itself or a negative value → `ValueError`; over 500 → `ValueError`.
- `stats.ts`: `quartiles(values: number[]): [min, q1, median, q3, max]` (linear interpolation).
- `candlestick` is a time kind with `candle=True`, period required; `boxplot` a time kind; `funnel` and `treemap` are category kinds (series `""`).

- [ ] **Step 1: Failing tests** (shape, quartiles, options per kind).
- [ ] **Step 2: Implement; run** backend and frontend suites — pass.
- [ ] **Step 3: Commit** "Charts: box plot, candlesticks, sankey, funnel and treemap".

### Task 10: Keep after restart

**Files:**
- Modify: `backend/src/bluenode/nodes/dashboard.py` (`UiChart`)
- Test: `backend/tests/nodes/test_chart.py`

**Interfaces:**
- File: `data_dir("charts") / f"{node_id}.json"` = `{"shape": str, "data": shape.to_disk()}`; written at most every 5 s (a pending timer) and in `on_stop`; read in `on_start` when `persist` is on. Another shape → file deleted. Unreadable → empty chart, `self.log.warning`.

- [ ] **Step 1: Failing tests**: survives stop/start for a time chart and a category chart (NodeHarness with `FakeRuntime.data_dir` → tmp), writes are debounced (two quick messages, one write), shape change deletes the file, corrupt JSON → empty + warning, `persist` off → nothing written. Time charts: restored points are re-emitted to the dashboard (`widget_series` filled).
- [ ] **Step 2: Implement; run** `uv run pytest tests/nodes/test_chart.py -q` — pass.
- [ ] **Step 3: Commit** "Chart: keep after restart".

### Task 11: Lot 3 in the test project, README, final check

- [ ] **Step 1:** Cases for sankey (links accepted, a self link caught), funnel, box plot, candlestick (complete), persistence (status). README lines. Screenshots of the lot-3 kinds in both themes.
- [ ] **Step 2:** Full run: `cd backend && uv run pytest -q`; `cd frontend && npm run check && npx vitest run && npm run build`.
- [ ] **Step 3: Commit** "Test project and README: the Chart kinds of lot 3".
