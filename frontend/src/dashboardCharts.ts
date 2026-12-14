export type ChartValue = {name: string; value: number; label?: string; color?: string; filter?: string|null};

export function rankedChartValues(items: ChartValue[]) {
  return [...items].sort((a,b) => b.value-a.value);
}
export type ChartHit = {dataIndex: number; seriesIndex?: number};
export type PlotTheme = {style: CSSStyleDeclaration; color: (token: string) => string};

export const plotGrid = {left: 0, right: 0, top: 0, bottom: 0, outerBoundsMode: 'none'} as const;
export const barDelay = (index: number) => Math.min(index * 27, 260);

export function chartColor(theme: PlotTheme, paint: string) {
  const variable = /^var\((--[\w-]+)\)$/.exec(paint);
  return (variable ? theme.color(variable[1]) : paint) || theme.color('--diagram-accent');
}

export function translucent(color: string, percent: number) {
  const hex = /^#([0-9a-f]{6})$/i.exec(color)?.[1];
  if (!hex) return `color-mix(in srgb, ${color} ${percent}%, transparent)`;
  const rgb = [0, 2, 4].map(offset => parseInt(hex.slice(offset, offset+2), 16));
  return `rgba(${rgb.join(',')},${percent/100})`;
}

export function valueAxis(theme: PlotTheme, end: number, interval: number) {
  return {
    type: 'value', min: 0, max: end, interval,
    axisLabel: {show: false}, axisTick: {show: false}, axisLine: {show: false},
    splitLine: {show: true, lineStyle: {color: theme.color('--diagram-rule'), type: 'dashed'}},
  } as const;
}

export function barPaint(tone: string, focal: boolean, horizontal: boolean) {
  return {
    color: {
      type: 'linear', x: 0, y: horizontal ? 0 : 1, x2: horizontal ? 1 : 0, y2: 0,
      colorStops: [
        {offset: 0, color: translucent(tone, focal ? 45 : 28)},
        {offset: 1, color: translucent(tone, focal ? 72 : 52)},
      ],
    },
    borderColor: translucent(tone, focal ? 90 : 68),
    borderWidth: 1,
    borderRadius: horizontal ? [0, 3, 3, 0] : [3, 3, 0, 0],
  };
}

export function chartTicks(peak: number) {
  const size = Math.max(1, peak / 4);
  const magnitude = 10 ** Math.floor(Math.log10(size));
  const step = ([1, 2, 2.5, 5, 10].find(candidate => candidate * magnitude >= size) ?? 10) * magnitude;
  return Array.from({length: 5}, (_, index) => index * Math.ceil(step));
}
