/** Prices are whole cents (or the like) everywhere except in what people read and type. */

export const money = (minor: number) => (minor / 100).toFixed(2).replace(/\.00$/, "");

export function minor(text: string): number {
  const parts = /^(\d{1,6})(?:\.(\d{1,2}))?$/.exec(text.trim());
  return parts ? Number(parts[1]) * 100 + Number((parts[2] ?? "").padEnd(2, "0")) : NaN;
}
