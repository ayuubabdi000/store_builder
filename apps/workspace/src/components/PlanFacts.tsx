import { fill, type Texts } from "@/lib/language";
import { priced } from "@/lib/money";

type Offer = { name: string; price_minor: number; currency: string; months: number };

/** The inside of a plan's card: name, price, and what it brings. Only spans, so that it may stand in a label. */
export function PlanFacts({ offer, facts, words }: { offer: Offer; facts: string[]; words: Texts["plan"] }) {
  const time = fill(offer.months === 1 ? words.forMonth : words.forMonths, { price: "", months: String(offer.months) }).trim();
  return (
    <span className="plan-facts">
      <strong>{offer.name}</strong>{" "}
      <span><b>{priced(offer.price_minor, offer.currency)}</b> {time}</span>{" "}
      {facts.map((one) => <span key={one} className="fact">{one} </span>)}
    </span>
  );
}
