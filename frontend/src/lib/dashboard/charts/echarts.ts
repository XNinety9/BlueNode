// ECharts with only what the Chart node draws (tree-shaken). Imported dynamically by ChartWidget.svelte,
// so it is fetched the first time a dashboard shows a chart, never by the editor.
import * as echarts from 'echarts/core';
import { BarChart, EffectScatterChart, LineChart, PieChart, RadarChart, ScatterChart } from 'echarts/charts';
import { GraphicComponent, GridComponent, LegendComponent, RadarComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';

echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  EffectScatterChart,
  PieChart,
  RadarChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  RadarComponent,
  GraphicComponent,
  SVGRenderer,
]);

export default echarts;
