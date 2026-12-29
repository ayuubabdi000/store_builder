import type { SupplierFacts as Facts } from "@/lib/api";
import { factLines } from "@/lib/suppliers";

/** What the marketplace says about a supplier. What it does not say is named too, and never left out. */
export function SupplierFacts({ facts }: { facts: Facts }) {
  const { known, unknown } = factLines(facts);
  return (
    <>
      {known.length > 0 && <ul className="tags" aria-label="About the supplier">{known.map(({ text, good }) => <li key={text} className={good ? "tag good" : "tag"}>{text}</li>)}</ul>}
      {unknown.length > 0 && <p className="hint">Not known: {unknown.join(", ")}</p>}
    </>
  );
}
