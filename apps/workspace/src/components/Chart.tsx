export type Bar = {
  /** The whole name, for the table, such as "December 27". */
  name: string;
  /** What stands below the bar. Can be empty when there are many. */
  short: string;
  value: number;
  /** A few signs above the bar, such as "$261" or "1.2K". */
  label: string;
  /** The exact value, for the table. */
  words: string;
  /** More about this bar, only in the table. */
  more: string;
};

const HEIGHT = 7.25; // rem

/** One bar for each day. People who cannot see it get the same numbers as a table (FR-210). */
export function Chart({ title, columns, bars }: { title: string; columns: [string, string, string]; bars: Bar[] }) {
  const most = Math.max(...bars.map((bar) => bar.value), 1);
  const few = bars.length <= 7;
  return (
    <>
      <div className="bars" aria-hidden="true">
        {bars.map((bar, index) => (
          <div key={bar.name} className={index === bars.length - 1 ? "today" : undefined}>
            {few && <span>{bar.value > 0 && bar.label}</span>}
            <i style={{ height: `${((bar.value / most) * HEIGHT).toFixed(2)}rem` }} />
            <span>{bar.short}</span>
          </div>
        ))}
      </div>
      <div className="hidden-label">
        <table>
          <caption>{title}</caption>
          <thead>
            <tr>{columns.map((name) => <th key={name} scope="col">{name}</th>)}</tr>
          </thead>
          <tbody>
            {bars.map((bar) => (
              <tr key={bar.name}><th scope="row">{bar.name}</th><td>{bar.words}</td><td>{bar.more}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
