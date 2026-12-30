import { date } from "@/lib/texts";

/** The day of the exchange rates, and the link that their source asks for. */
export function RatesNote({ day }: { day: string }) {
  return (
    <p className="hint" suppressHydrationWarning>
      Sums from another currency are about right, with the rates of {date(`${day}T12:00:00Z`)}.{" "}
      <a href="https://www.exchangerate-api.com" target="_blank" rel="noreferrer">Rates By Exchange Rate API</a>
    </p>
  );
}
