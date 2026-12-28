import type { Metadata } from "next";
import Link from "next/link";
import { Icon } from "@/components/Icon";
import type { Orders, OrderState, Waiting } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { OrdersWork } from "./OrdersWork";

export const metadata: Metadata = { title: "Orders" };

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ page?: string; state?: string; step?: string }> };
const KNOWN: readonly string[] = ["new", "done", "canceled", "all"];
/** Where real orders are. What needs the owner comes first. */
const PLACES: [Exclude<keyof Waiting, "late" | "slow_requests">, string][] = [
  ["requests", "Help"],
  ["to_check", "Check payment"],
  ["to_deliver", "To deliver"],
  ["to_return", "Money to return"],
  ["to_pay", "Not paid yet"],
  ["under_way", "On the way"],
  ["delivered", "Delivered"],
  ["canceled", "Canceled"],
];

export default async function OrdersPage({ params, searchParams }: Props) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const asked = await searchParams;
  const page = Math.min(Math.max(1, Number.parseInt(asked.page ?? "1", 10) || 1), 10_000);
  const read = (which: string) => load<Orders>(`${path}/orders?page=${page}${which === "all" ? "" : `&state=${which}`}`);

  const first = await read("all");
  if (first.waiting) return <RealList path={path} all={first} waiting={first.waiting} wanted={asked.step} page={page} />;

  // Without a choice, the page shows what waits, or everything if nothing does.
  let state = (KNOWN.includes(asked.state ?? "") ? asked.state : "new") as OrderState | "all";
  let list = state === "all" ? first : await read(state);
  if (!asked.state && list.counts.new === 0) {
    list = first;
    state = "all";
  }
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
        <OrdersWork
          path={path}
          list={list}
          chosen={state}
          by="state"
          page={page}
          choices={[["new", "New", waiting], ["done", "Done", done], ["canceled", "Canceled", canceled], ["all", "All", waiting + done + canceled]]}
        />
      )}
    </main>
  );
}

type Real = { path: string; all: Orders; waiting: Waiting; wanted: string | undefined; page: number };

/** A store that has had a real order. Old tests are only under "All". */
async function RealList({ path, all, waiting, wanted, page }: Real) {
  const needs = PLACES.slice(0, 4).filter(([id]) => waiting[id] > 0);
  const chosen = wanted === "all" || PLACES.some(([id]) => id === wanted) ? wanted! : (needs[0]?.[0] ?? "all");
  const list = chosen === "all" ? all : await load<Orders>(`${path}/orders?page=${page}&step=${chosen}`);
  const { new: fresh, done, canceled } = all.counts;
  const said = [
    waiting.requests > 0 && (waiting.requests === 1 ? "1 request for help" : `${waiting.requests} requests for help`),
    waiting.to_check > 0 && (waiting.to_check === 1 ? "1 payment to check" : `${waiting.to_check} payments to check`),
    waiting.to_deliver > 0 && (waiting.to_deliver === 1 ? "1 order to deliver" : `${waiting.to_deliver} orders to deliver`),
    waiting.to_return > 0 && `money to return for ${waiting.to_return === 1 ? "1 order" : `${waiting.to_return} orders`}`,
  ].filter(Boolean);
  const late = waiting.late === 1 ? "One payment waits" : `${waiting.late} payments wait`;
  return (
    <main className="page products-page">
      <h1>Orders</h1>
      <p>
        <strong>{said.length === 0 ? "Nothing waits for you." : `For you: ${said.join(", ")}.`}</strong> Details of shoppers are deleted 30
        days after their order has ended.
      </p>
      {waiting.late > 0 && (
        <p className="notice">
          <strong>{late} for you for a long time.</strong> The shopper cannot do anything. Look into your account, and answer.
        </p>
      )}
      {waiting.slow_requests > 0 && (
        <p className="notice">
          <strong>Somebody has waited for your answer for more than 3 days.</strong> Please look under “Help” first.
        </p>
      )}
      <OrdersWork
        path={path}
        list={list}
        chosen={chosen}
        by="step"
        page={page}
        choices={[
          ...PLACES.filter(([id], index) => id === "to_check" || id === "to_deliver" || waiting[id] > 0 || id === chosen).map(([id, name]): [string, string, number] => [id, name, waiting[id]]),
          ["all", "All", fresh + done + canceled],
        ]}
      />
    </main>
  );
}
