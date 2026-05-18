// Shared color palette for the multi-lap comparison feature.
// Index 0 = current lap (accent yellow, matches the rest of the UI).
// Indexes 1..N = comparison laps in distinct hues for quick visual diff.
export const COMPARE_COLORS = [
  "#e8ff3a", // current lap — accent
  "#3af0ff", // cyan
  "#ff8c3a", // orange
  "#c97fff", // violet
  "#3affa0", // green (fallback)
] as const;

export function compareColor(index: number): string {
  return COMPARE_COLORS[index % COMPARE_COLORS.length]!;
}
