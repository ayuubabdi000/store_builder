import type { Metadata } from "next";
import Link from "next/link";
import type { Codes } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { CodesWork } from "./CodesWork";

export const metadata: Metadata = { title: "Discounts" };

export default async function DiscountsPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const codes = await load<Codes>(`${path}/codes`);
  return (
    <main className="page products-page slim">
      <h1>Discounts</h1>
      <section className="card" aria-labelledby="lower">
        <h2 id="lower">Lower a price for a time</h2>
        <p>
          Open <Link href={`${path}/products`}>your products</Link>, and choose “Costs and discount”, then “Lower the price”. Shoppers see both prices, and it ends by
          itself.
          {codes.lowered > 0 && ` ${codes.lowered === 1 ? "1 product is" : `${codes.lowered} products are`} lowered now or soon.`}
        </p>
      </section>
      <CodesWork path={path} first={codes} />
    </main>
  );
}
