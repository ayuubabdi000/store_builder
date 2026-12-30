import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Reported reviews" };

type Reported = {
  id: string;
  address: string | null;
  account_id: string | null;
  product: string;
  stars: number;
  text: string;
  reason: "insult" | "names_somebody" | "no_review";
  at: string;
};
const REASONS = { insult: "an insult", names_somebody: "it names somebody", no_review: "it is no review" };

/** Reviews that an owner has reported. They stay visible until this decision. */
export default async function ReportedReviewsPage() {
  const found = await askOperator<Reported[]>("/product-reviews");
  if ("needs" in found) return <ProofPage />;
  return (
    <Overview here="Reviews" title="Reported reviews">
      <p>Remove only an insult, a review that names somebody, or one that is no review. A bad opinion stays.</p>
      {found.data.length === 0 && <p className="empty">Nothing is waiting for you.</p>}
      {found.data.map((one) => (
        <section key={one.id} className="card" aria-labelledby={`review-${one.id}`}>
          <h2 id={`review-${one.id}`}>{one.product}: {one.stars} of 5 stars</h2>
          <p className="address lines">{one.text ? <q>{one.text}</q> : "Without words"}</p>
          <p>The owner says: {REASONS[one.reason]}.</p>
          <p className="hint">{one.address ?? "A store that is not online"}, since {day(one.at)}</p>
          {one.account_id && <p><Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>The owner&apos;s account</Link></p>}
          <OperatorForm
            path={`/product-reviews/${one.id}`}
            fields={[
              { name: "decision", label: "Decision", options: [["kept", "It stays"], ["removed", "Remove it for good"]] },
              { name: "why", label: "Why?", hint: "The owner reads it, and the shopper too if you remove it.", type: "long", least: 3 },
            ]}
            button="Decide"
          />
        </section>
      ))}
    </Overview>
  );
}
