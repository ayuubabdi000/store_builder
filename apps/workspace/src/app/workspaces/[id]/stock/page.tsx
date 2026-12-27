import type { Metadata } from "next";
import Link from "next/link";
import type { Stock } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { StockWork } from "./StockWork";

export const metadata: Metadata = { title: "Stock" };

export default async function StockPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const stock = await load<Stock>(`${path}/stock`);
  return (
    <main className="page products-page">
      <h1>Stock</h1>
      <p>
        Write how many pieces you have. Each order takes its pieces away, and canceling an order returns them. At 0, shoppers cannot buy the
        product. They never see the number, unless they ask for more than you have.
      </p>
      {stock.products.length === 0 ? (
        <p className="empty">
          There is nothing to count yet. <Link href={`${path}/products`}>Approve your products</Link> first.
        </p>
      ) : (
        <StockWork path={path} first={stock} />
      )}
    </main>
  );
}
