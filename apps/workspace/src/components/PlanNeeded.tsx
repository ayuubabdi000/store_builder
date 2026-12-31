import Link from "next/link";
import { priced } from "@/lib/money";
import { openPrices } from "@/lib/session";

/** Said at the first step, and not at the last button (012, FR-1106). */
export async function PlanNeeded() {
  const prices = await openPrices();
  const [cheapest] = [...(prices?.plans ?? [])].sort((a, b) => a.price_minor - b.price_minor);
  return (
    <section className="card" aria-labelledby="plan-needed">
      <h2 id="plan-needed">What you can do without paying</h2>
      <p>
        You can add your photos, name, logo, and prices, choose a look, and see your finished store in private. <strong>Putting it online needs a paid
        plan</strong>, and so does everything that the AI does.
        {cheapest && ` Plans begin at ${priced(cheapest.price_minor, cheapest.currency)} for ${cheapest.months === 1 ? "a month" : `${cheapest.months} months`}.`}
      </p>
      <p><Link href="/account/plan">Look at the plans</Link></p>
    </section>
  );
}
