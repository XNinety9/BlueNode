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
