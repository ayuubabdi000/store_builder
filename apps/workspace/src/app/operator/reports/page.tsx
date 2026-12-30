import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import type { Step } from "@/lib/api";
import { day } from "@/lib/texts";
import { STEPS } from "../../workspaces/[id]/orders/OrderCard";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Reported stores" };

/** Without anything about the shopper, and without written words. */
type ReportedOrder = { number: number; paid: boolean; steps: { step: Step; at: string; by: "shopper" | "owner" | "time" }[] };
const BY = { shopper: "by the shopper", owner: "by the owner", time: "by itself" };

type Reported = {
  store_id: string;
  address: string | null;
  account_id: string | null;
  reports: { reason: string; text: string; email: string | null; created_at: string; order: ReportedOrder | null }[];
};

export default async function ReportsPage() {
  const found = await askOperator<Reported[]>("/reports");
  if ("needs" in found) return <ProofPage />;
  return (
    <Overview here="Reports" title="Reported stores">
      {found.data.length === 0 && <p className="empty">There are no new reports.</p>}
      {found.data.map((store) => (
        <section key={store.store_id} className="card" aria-labelledby={`store-${store.store_id}`}>
          <h2 id={`store-${store.store_id}`}>{store.address ?? "A store"}: {store.reports.length === 1 ? "1 report" : `${store.reports.length} reports`}</h2>
          <ul className="plain-list">
            {store.reports.map((one) => (
              <li key={one.created_at}>
                <strong>{one.reason.replaceAll("_", " ")}</strong>
                <span>{one.text}</span>
                {one.order && (
                  <span>
                    About order {one.order.number}, {one.order.paid ? "paid" : "not paid"}:{" "}
                    {one.order.steps.map(({ step, at, by }, index) => `${index === 0 ? "ordered" : STEPS[step].toLowerCase()} ${BY[by]} on ${day(at)}`).join("; ")}.
                  </span>
                )}
                <span className="hint">{day(one.created_at)}{one.email && `, ${one.email}`}</span>
              </li>
            ))}
          </ul>
          {store.account_id && <p><Link href={`/operator/accounts/${store.account_id}`}>The owner&apos;s account</Link></p>}
          <OperatorForm
            path={`/stores/${store.store_id}/reports`}
            fields={[
              { name: "decision", label: "Decision", options: [["kept", "The store stays online"], ["blocked", "Block the store"]] },
              { name: "note", label: "Why? (the owner sees it if you block)", type: "long", least: 3 },
            ]}
            button="Decide"
          />
        </section>
      ))}
    </Overview>
  );
}
