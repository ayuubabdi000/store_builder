import type { Metadata } from "next";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { OperatorForm } from "../../OperatorForm";
import { Overview, ProofPage } from "../../Overview";

export const metadata: Metadata = { title: "One store" };

type Private = {
  name: string;
  brief: Record<string, string | null>;
  brand: Record<string, string | null> | null;
  products: { name: string; description: string; price_minor: number; status: string }[];
  changes: { request: string; status: string; created_at: string }[];
  orders: { number: number; customer_name: string | null; customer_email: string | null; total_minor: number; currency: string }[];
  pictures: { id: string; alt: string; status: string }[];
};

export default async function StorePage({ params }: { params: Promise<{ store: string }> }) {
  const id = encodeURIComponent((await params).store);
  const found = await askOperator<Private>(`/stores/${id}/private`);
  if ("needs" in found && found.needs === "proof") return <ProofPage />;
  const seen = "data" in found ? found.data : null;
  const lines = (record: Record<string, string | null>) =>
    Object.entries(record).filter(([, value]) => value).map(([key, value]) => <li key={key}><strong>{key.replaceAll("_", " ")}:</strong> {value}</li>);
  return (
    <Overview here="Accounts" title={seen ? seen.name : "One store"}>
      <section className="card" aria-labelledby="block">
        <h2 id="block">Block or open</h2>
        <p>A blocked store is offline at once. Its owner sees the reason.</p>
        <OperatorForm path={`/stores/${id}/block`} fields={[{ name: "reason", label: "Reason (the owner sees it)", type: "long", least: 3 }]} button="Block this store" sure="Block this store?" />
        <OperatorForm method="DELETE" path={`/stores/${id}/block`} button="Lift the block" quiet />
      </section>
      {!seen ? (
        <section className="card" aria-labelledby="private">
          <h2 id="private">Private content</h2>
          <p>
            Texts, pictures that are not published, and shoppers are private. You can open them for one hour, only to look. Your reason is
            recorded, and <strong>the owner sees it</strong>.
          </p>
          <OperatorForm path={`/stores/${id}/grant`} fields={[{ name: "reason", label: "Why do you need to see it?", type: "long", least: 10 }]} button="Open for one hour" />
        </section>
      ) : (
        <>
          <p className="notice">You are looking at private content. The owner sees that you did.</p>
          <section className="card" aria-labelledby="brief"><h2 id="brief">Brief</h2><ul>{lines(seen.brief)}</ul></section>
          {seen.brand && <section className="card" aria-labelledby="brand"><h2 id="brand">Brand</h2><ul>{lines(seen.brand)}</ul></section>}
          <section className="card" aria-labelledby="products">
            <h2 id="products">Products</h2>
            <ul>{seen.products.map((one) => <li key={one.name}><strong>{one.name}</strong> ({one.status}): {one.description}</li>)}</ul>
          </section>
          <section className="card" aria-labelledby="changes">
            <h2 id="changes">Wishes</h2>
            <ul>{seen.changes.map((one) => <li key={one.created_at}>{day(one.created_at)}, {one.status}: {one.request}</li>)}</ul>
          </section>
          <section className="card" aria-labelledby="orders">
            <h2 id="orders">Test orders</h2>
            <ul>{seen.orders.map((one) => <li key={one.number}>Order {one.number}: {one.customer_name ?? "deleted"}, {one.customer_email ?? "deleted"}</li>)}</ul>
          </section>
          <section className="card" aria-labelledby="pictures">
            <h2 id="pictures">Pictures</h2>
            <ul>
              {seen.pictures.map((one) => (
                <li key={one.id}><a href={`/api/v1/operator/stores/${id}/private/pictures/${one.id}`} target="_blank" rel="noreferrer">{one.alt}</a> ({one.status})</li>
              ))}
            </ul>
          </section>
        </>
      )}
    </Overview>
  );
}
