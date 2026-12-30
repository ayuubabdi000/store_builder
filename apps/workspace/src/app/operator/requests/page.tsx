import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Real orders" };

type RealStore = { store_id: string; email: string | null; address: string | null; asked_at: string | null; orders: number };

/** Stores that want real orders, and those that have them. */
export default async function RequestsPage() {
  const found = await askOperator<Record<"asked" | "given", RealStore[]>>("/requests");
  if ("needs" in found) return <ProofPage />;
  const { asked, given } = found.data;
  const list = (stores: RealStore[], look: string) => (
    <ul className="plain-list">
      {stores.map((store) => (
        <li key={store.store_id}>
          <strong>{store.address ?? "A store that is not online"}</strong>
          <span>{store.email}</span>
          <span className="hint">
            {store.asked_at && `Asked on ${day(store.asked_at)}, `}{store.orders === 1 ? "1 real order" : `${store.orders} real orders`}
          </span>
          <Link href={`/operator/requests/${store.store_id}`} prefetch={false}>{look}<span className="hidden-label"> {store.address ?? store.email}</span></Link>
        </li>
      ))}
    </ul>
  );
  return (
    <Overview here="Requests" title="Real orders">
      <section className="card" aria-labelledby="asked">
        <h2 id="asked">Stores that want real orders</h2>
        {asked.length === 0 ? <p>Nobody is waiting.</p> : list(asked, "Look at it and decide")}
      </section>
      <section className="card" aria-labelledby="given">
        <h2 id="given">Stores that may take real orders</h2>
        {given.length === 0 ? <p>None yet.</p> : list(given, "Look at it, or stop it")}
      </section>
    </Overview>
  );
}
