import type { Metadata } from "next";
import Link from "next/link";
import type { Selling } from "@/lib/api";
import { askOperator } from "@/lib/operator";
import { OperatorForm } from "../../OperatorForm";
import { Overview, ProofPage } from "../../Overview";

export const metadata: Metadata = { title: "One request" };

type OneStore = Pick<Selling, "methods" | "areas" | "collect" | "returns" | "return_days" | "missing"> & {
  store_id: string;
  account_id: string | null;
  email: string | null;
  address: string | null;
  orders: number;
  real: NonNullable<Selling["real"]>;
  contact: { name: string; email: string; phone: string; whatsapp: boolean } | null;
};

const REASON = { name: "reason", label: "Reason (the owner reads it)", type: "long", least: 3 } as const;

/** Everything that is needed for a yes or a no. Opening it is recorded, because it shows payment numbers. */
export default async function RequestPage({ params }: { params: Promise<{ store: string }> }) {
  const id = encodeURIComponent((await params).store);
  const found = await askOperator<OneStore>(`/requests/${id}`);
  if ("needs" in found) return <ProofPage />;
  const store = found.data;
  const { state, reason } = store.real;
  return (
    <Overview here="Requests" title={store.address ?? "A store that is not online"}>
      <p className="example">You see how this owner receives money. That you looked is in the record.</p>
      <section className="card" aria-labelledby="who">
        <h2 id="who">Who sells here</h2>
        <ul className="plain-list">
          <li><strong>Contact</strong><span>{store.contact ? `${store.contact.name}, ${store.contact.email}, ${store.contact.phone || "no phone"}` : "None"}</span></li>
          <li><strong>Account</strong><span>{store.account_id ? <Link href={`/operator/accounts/${store.account_id}`} prefetch={false}>{store.email}</Link> : store.email}</span></li>
        </ul>
      </section>
      <section className="card" aria-labelledby="how">
        <h2 id="how">Payment, delivery, and returns</h2>
        <ul className="plain-list">
          {store.methods.map((one) => (
            <li key={one.id}>
              <strong>{one.kind === "cash" ? "Cash on delivery" : one.service}</strong>
              <span>{one.kind === "cash" ? "No number" : `${one.number}, ${one.name}`}{!one.on && " (off)"}</span>
            </li>
          ))}
          {store.areas.map((one) => <li key={one.id}><strong>{one.name}</strong><span>{one.time || "No time given"}</span></li>)}
          {store.collect.on && <li><strong>Collecting</strong><span>{store.collect.place}</span></li>}
          <li><strong>{store.return_days > 0 ? `Returns within ${store.return_days} days` : "Returns"}</strong><span>{store.returns || "No text"}</span></li>
        </ul>
        {store.missing.length > 0 && <p className="problem">Missing by now: {store.missing.join(", ")}</p>}
      </section>
      <section className="card" aria-labelledby="decide">
        <h2 id="decide">{state === "asked" ? "Decide" : state === "given" ? "This store may take real orders" : "Decided"}</h2>
        {state === "asked" ? (
          <>
            <p>Open the store and look: does it sell something forbidden? Does the name of the receiver fit the owner?</p>
            <OperatorForm path={`/stores/${id}/real`} more={{ decision: "given" }} button="Allow real orders" sure="Allow real orders for this store?" />
            <OperatorForm path={`/stores/${id}/real`} more={{ decision: "refused" }} fields={[REASON]} button="Refuse" quiet />
          </>
        ) : state === "given" ? (
          <OperatorForm path={`/stores/${id}/real`} more={{ decision: "stopped" }} fields={[REASON]} button="Stop real orders" sure="Stop real orders of this store now?" />
        ) : (
          <p>{state === "refused" ? "You refused it." : "You stopped it."} {reason}</p>
        )}
      </section>
    </Overview>
  );
}
