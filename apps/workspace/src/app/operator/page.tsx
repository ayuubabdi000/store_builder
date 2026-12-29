import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { WORKS } from "@/lib/works";
import { OperatorForm } from "./OperatorForm";
import { Overview, ProofPage } from "./Overview";

type Numbers = Record<"accounts" | "stores" | "online" | "work" | "failures" | "new_reports" | "requests" | "reviews" | "product_reviews" | "plan_payments" | "checkouts", number> & { parts: string[]; dear: { kind: string; percent: number }[] };
const NAMES: [keyof Omit<Numbers, "parts" | "dear">, string][] = [
  ["accounts", "Accounts"],
  ["stores", "Stores"],
  ["online", "Online now"],
  ["work", "Work in 24 hours"],
  ["failures", "Of these failed"],
  ["new_reports", "New reports"],
  ["requests", "Requests"],
  ["reviews", "To decide"],
  ["product_reviews", "Reported reviews"],
  ["plan_payments", "Payments to check"],
  ["checkouts", "Unclear payments"],
];

export default async function OperatorPage() {
  const found = await askOperator<Numbers>("/overview");
  if ("needs" in found) return <ProofPage />;
  const { parts, dear } = found.data;
  return (
    <Overview here="Overview" title="Overview">
      {parts.length === 0 ? (
        <p className="success">Everything runs.</p>
      ) : (
        <p className="notice"><strong>Needs you:</strong> {parts.join(", ")}. The server guide says what to do first.</p>
      )}
      {dear.length > 0 && (
        <p className="notice">
          <strong>AI work costs too much for its price:</strong> {dear.map((one) => `${WORKS[one.kind] ?? one.kind} (${one.percent} percent)`).join(", ")}.{" "}
          <Link href="/operator/earnings">Look at your earnings</Link>
        </p>
      )}
      <ul className="numbers">
        {NAMES.map(([key, name]) => <li key={key}><strong>{found.data[key]}</strong> {name}</li>)}
      </ul>
      {found.data.plan_payments + found.data.checkouts > 0 && <p><Link href="/operator/plans">Check who has paid</Link></p>}
      {found.data.new_reports > 0 && <p><Link href="/operator/reports">Read the new reports</Link></p>}
      {found.data.requests > 0 && <p><Link href="/operator/requests">Look at the stores that want real orders</Link></p>}
      {found.data.reviews > 0 && <p><Link href="/operator/reviews">Decide what may be sold</Link></p>}
      <section className="card" aria-labelledby="invite">
        <h2 id="invite">Invite somebody</h2>
        <p>The link works once, for 7 days, and only for this address. Send it to the person yourself.</p>
        <OperatorForm path="/invitations" fields={[{ name: "email", label: "Email address", type: "email" }]} button="Make an invitation" />
      </section>
    </Overview>
  );
}
