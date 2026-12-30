import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Unclear goods" };

type Waiting = {
  id: string;
  address: string | null;
  account_id: string | null;
  rule: string;
  about: "brief" | "product";
  product: string | null;
  found: string;
  by: "word" | "agent" | "new_rule";
  objection: string | null;
  at: string;
};

const WHY = {
  word: "A word was found:",
  agent: "The AI was not sure, and names no word.",
  new_rule: "You changed a rule, and this store is online already. A word was found:",
};

/** Questions that no program may answer. */
export default async function ReviewsPage() {
  const found = await askOperator<Waiting[]>("/reviews");
  if ("needs" in found) return <ProofPage />;
  return (
    <Overview here="To decide" title="Unclear goods">
      {found.data.length === 0 && <p className="empty">Nothing is waiting for you.</p>}
      {found.data.map((one) => (
        <section key={one.id} className="card" aria-labelledby={`review-${one.id}`}>
          <h2 id={`review-${one.id}`}>{one.rule}: {one.product ? `“${one.product}”` : "a whole business"}</h2>
          <p>{WHY[one.by]} {one.found && <q>{one.found}</q>}</p>
          {one.objection && <p><strong>The owner says:</strong> {one.objection}</p>}
          <p className="hint">{one.address ?? "A store that is not online"}, since {day(one.at)}</p>
          {one.account_id && <p><Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>The owner&apos;s account</Link></p>}
          <OperatorForm
            path={`/reviews/${one.id}`}
            fields={[
              { name: "decision", label: "Decision", options: [["allowed", "Allowed"], ["refused", "Not allowed"]] },
              { name: "answer", label: "Why? (the owner reads it)", hint: "Needed if you do not allow it.", type: "long", optional: true },
            ]}
            button="Decide"
          />
        </section>
      ))}
    </Overview>
  );
}
