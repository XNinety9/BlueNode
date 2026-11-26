// Statistics the chart widget computes from streamed numbers (histogram bins, box plot quartiles).

/** Counts of `values` in `n` equal ranges between their min and max; the last range includes the max. */
export function bins(values: number[], n: number): { edges: number[]; counts: number[] } {
  if (!values.length) return { edges: [], counts: [] };
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  if (lo === hi) return { edges: [lo, hi], counts: [values.length] };
  const width = (hi - lo) / n;
  const edges = Array.from({ length: n + 1 }, (_, i) => (i === n ? hi : lo + i * width));
  const counts = new Array(n).fill(0);
  for (const v of values) counts[Math.min(n - 1, Math.floor((v - lo) / width))]++;
  return { edges, counts };
}

/** [min, q1, median, q3, max] of `values` (linear interpolation between ranks); null without values. */
export function quartiles(values: number[]): [number, number, number, number, number] | null {
  if (!values.length) return null;
  const v = [...values].sort((a, b) => a - b);
  const at = (q: number) => {
    const pos = (v.length - 1) * q;
    const lo = Math.floor(pos);
    return v[lo] + (v[Math.min(lo + 1, v.length - 1)] - v[lo]) * (pos - lo);
  };
  return [v[0], at(0.25), at(0.5), at(0.75), v[v.length - 1]];
}
