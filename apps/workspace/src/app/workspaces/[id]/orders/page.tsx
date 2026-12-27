import type { Metadata } from "next";
import Link from "next/link";
import { Icon } from "@/components/Icon";
import type { Orders, OrderState } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { OrdersWork } from "./OrdersWork";

export const metadata: Metadata = { title: "Orders" };

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ page?: string; state?: string }> };
const KNOWN: readonly string[] = ["new", "done", "canceled", "all"];

export default async function OrdersPage({ params, searchParams }: Props) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const asked = await searchParams;
  const page = Math.min(Math.max(1, Number.parseInt(asked.page ?? "1", 10) || 1), 10_000);
  const read = (which: string) => load<Orders>(`${path}/orders?page=${page}${which === "all" ? "" : `&state=${which}`}`);

  // Without a choice, the page shows what waits, or everything if nothing does.
  let state = (KNOWN.includes(asked.state ?? "") ? asked.state : "new") as OrderState | "all";
  let list = await read(state);
  if (!asked.state && list.counts.new === 0) list = await read((state = "all"));
  const { new: waiting, done, canceled } = list.counts;
  return (
    <main className="page products-page">
      <h1>Orders</h1>
      <p>
        <strong>
          {waiting === 0 ? "No order waits for you." : waiting === 1 ? "1 new order waits for you." : `${waiting} new orders wait for you.`}
        </strong>{" "}
        Names and email addresses are deleted after 30 days.
      </p>
      <p className="success with-icon">
        <Icon name="orders" />
        <span><strong>Every order is a test.</strong> Nobody paid, and nothing needs to be shipped.</span>
      </p>
      {waiting + done + canceled === 0 ? (
        <p className="empty">
          There are no orders yet. Shoppers can place test orders once your store is <Link href={`${path}/deploy`}>published</Link>.
        </p>
      ) : (
        <OrdersWork path={path} list={list} state={state} page={page} />
      )}
    </main>
  );
}
