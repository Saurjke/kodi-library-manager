import {init, use} from 'echarts/core';
import {BarChart, CustomChart, PieChart} from 'echarts/charts';
import {GridComponent} from 'echarts/components';
import {SVGRenderer} from 'echarts/renderers';

use([BarChart, CustomChart, PieChart, GridComponent, SVGRenderer]);

export function createPlot(element: HTMLElement) {
  return init(element, undefined, {renderer: 'svg'});
}
