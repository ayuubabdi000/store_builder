/** Prices are whole cents (or the like) everywhere except in what people read and type. This is for typing. */

export const money = (minor: number) => (minor / 100).toFixed(2).replace(/\.00$/, "");

/** For reading, everywhere the same: "$1.50", and "$2" without empty cents. */
export const priced = (minor: number, currency: string) =>
  new Intl.NumberFormat("en", { style: "currency", currency, minimumFractionDigits: minor % 100 === 0 ? 0 : 2 }).format(minor / 100);

export function minor(text: string): number {
  const parts = /^(\d{1,6})(?:\.(\d{1,2}))?$/.exec(text.trim().replace(",", "."));
  return parts ? Number(parts[1]) * 100 + Number((parts[2] ?? "").padEnd(2, "0")) : NaN;
}

const MILLION = 1_000_000;

/** Costs of AI are whole millionths of a dollar: "0.15" is 150000. */
export function micro(text: string): number {
  const parts = /^(\d{1,3})(?:\.(\d{1,6}))?$/.exec(text.trim().replace(",", "."));
  return parts ? Number(parts[1]) * MILLION + Number((parts[2] ?? "").padEnd(6, "0")) : NaN;
}

/** As it is typed: 150000 is "0.15". */
export const dollars = (amount: number) =>
  `${Math.floor(amount / MILLION)}.${String(amount % MILLION).padStart(6, "0")}`.replace(/\.?0+$/, "");

/** For reading: four digits after the point for less than a dollar, because one job costs so little. */
export const cost = (amount: number) =>
  new Intl.NumberFormat("en", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: Math.abs(amount) < MILLION ? 4 : 2,
  }).format(amount / MILLION);
