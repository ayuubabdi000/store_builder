import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { WORKS } from "@/lib/works";
import { OperatorForm } from "./OperatorForm";
import { Overview, ProofPage } from "./Overview";

export const metadata: Metadata = { title: "Overview" };

type Numbers = Record<"accounts" | "stores" | "online" | "work" | "failures" | "new_reports" | "requests" | "reviews" | "product_reviews" | "plan_payments" | "checkouts", number> & { parts: string[]; dear: { kind: string; percent: number }[] };
type Count = keyof Omit<Numbers, "parts" | "dear">;
/** What only the operator can do, with the page for it. */
const DECIDE: [Count, one: string, many: string, page: string, act: string][] = [
  ["new_reports", "new report about a store", "new reports about stores", "reports", "Read it"],
  ["requests", "store that wants real orders", "stores that want real orders", "requests", "Look at it"],
  ["reviews", "text or product to decide", "texts or products to decide", "reviews", "Decide"],
  ["product_reviews", "reported review", "reported reviews", "product-reviews", "Decide"],
  ["plan_payments", "payment to check", "payments to check", "plans", "Compare it"],
  ["checkouts", "unclear payment", "unclear payments", "plans", "Look at it"],
];
const NUMBERS: [Count, string, string][] = [
  ["accounts", "Accounts", "accounts"],
  ["stores", "Stores", "accounts"],
  ["online", "Online now", "servers"],
  ["work", "Work in 24 hours", "earnings"],
  ["failures", "Of these failed", "earnings"],
];

export default async function OperatorPage() {
  const found = await askOperator<Numbers>("/overview");
  if ("needs" in found) return <ProofPage />;
  const { parts, dear } = found.data;
  const needs = DECIDE.filter(([key]) => found.data[key] > 0);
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
      <section className="card" aria-labelledby="needs">
        <h2 id="needs">What needs you</h2>
        {needs.length === 0 ? (
          <p>Nothing. Everything is decided.</p>
        ) : (
          <ul className="needs">
            {needs.map(([key, one, many, page, act]) => (
              <li key={key}><Link href={`/operator/${page}`} prefetch={false}><span>{found.data[key]} {found.data[key] === 1 ? one : many}</span><span>{act}</span></Link></li>
            ))}
          </ul>
        )}
      </section>
      <ul className="numbers">
        {NUMBERS.map(([key, name, page]) => <li key={key}><strong>{found.data[key]}</strong> <Link href={`/operator/${page}`} prefetch={false}>{name}</Link></li>)}
      </ul>
      <section className="card" aria-labelledby="invite">
        <h2 id="invite">Invite somebody</h2>
        <p>The link works once, for 7 days, and only for this address. Send it to the person yourself.</p>
        <OperatorForm path="/invitations" fields={[{ name: "email", label: "Email address", type: "email" }]} button="Make an invitation" />
      </section>
    </Overview>
  );
}
