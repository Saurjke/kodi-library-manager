export type ChartValue = {name: string; value: number; label?: string; color?: string};

export function chartTicks(peak: number) {
  const size = Math.max(1, peak / 4);
  const magnitude = 10 ** Math.floor(Math.log10(size));
  const step = ([1, 2, 2.5, 5, 10].find(candidate => candidate * magnitude >= size) ?? 10) * magnitude;
  return Array.from({length: 5}, (_, index) => index * Math.ceil(step));
}
