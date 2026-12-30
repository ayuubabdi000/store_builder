import type { Metadata } from "next";
import type { Selling } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { Delivery } from "./Delivery";
import { Methods } from "./Methods";
import { RealOrders } from "./RealOrders";
import { TaxForm } from "./TaxForm";

export const metadata: Metadata = { title: "Payment and delivery" };

export default async function SellingPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const selling = await load<Selling>(`${path}/selling`);
  return (
    <main className="page products-page slim">
      <h1>Payment and delivery</h1>
      <p>Shoppers pay you directly. Store Builder never receives the money, and never asks for a card or a PIN.</p>
      <RealOrders path={path} selling={selling} />
      <Methods path={path} selling={selling} />
      <Delivery path={path} selling={selling} />
      <TaxForm path={path} selling={selling} />
    </main>
  );
}
