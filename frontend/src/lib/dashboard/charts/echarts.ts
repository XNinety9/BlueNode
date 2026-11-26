// ECharts with only what the Chart node draws (tree-shaken). Imported dynamically by ChartWidget.svelte,
// so it is fetched the first time a dashboard shows a chart, never by the editor.
import * as echarts from 'echarts/core';
import {
  BarChart,
  BoxplotChart,
  CandlestickChart,
  EffectScatterChart,
  FunnelChart,
  HeatmapChart,
  LineChart,
  PieChart,
  RadarChart,
  SankeyChart,
  ScatterChart,
  TreemapChart,
} from 'echarts/charts';
import {
  CalendarComponent,
  GraphicComponent,
  GridComponent,
  LegendComponent,
  RadarComponent,
  TooltipComponent,
  VisualMapComponent,
} from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';

echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  EffectScatterChart,
  PieChart,
  RadarChart,
  HeatmapChart,
  BoxplotChart,
  CandlestickChart,
  FunnelChart,
  TreemapChart,
  SankeyChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  RadarComponent,
  GraphicComponent,
  VisualMapComponent,
  CalendarComponent,
  SVGRenderer,
]);

export default echarts;
