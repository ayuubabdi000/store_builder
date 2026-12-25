import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { Orders, StoreState } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { day } from "@/lib/texts";

export const metadata: Metadata = { title: "Test orders" };

const price = (minor: number, currency: string) =>
  new Intl.NumberFormat("en", { style: "currency", currency }).format(minor / 100);

/** Only for reading. Nothing on this page can change an order. */
export default async function OrdersPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [store, { total, orders }] = await Promise.all([
    load<StoreState>(`${path}/store`),
    load<Orders>(`${path}/orders`),
  ]);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/${store.created ? "preview" : "products"}`} className="back">
          {store.created ? "Your store" : "Your products"}
        </Link>
        <h1>Test orders</h1>
        <p>
          <strong>Every order is a test.</strong> Nobody paid, and nothing needs to be shipped. Names and email
          addresses are deleted after 30 days.
        </p>
        {orders.length === 0 ? (
          <p className="empty">
            There are no orders yet. Shoppers can place test orders once your store is{" "}
            <Link href={`${path}/deploy`}>published</Link>.
          </p>
        ) : (
          <>
            <p className="hint">
              {total === 1 ? "1 order" : `${total} orders`}
              {total > orders.length && `. These are the newest ${orders.length}.`}
            </p>
            <ul className="orders">
              {orders.map((order) => (
                <li key={order.number} className="card">
                  <h2>
                    Order {order.number} <span className="tag">Test</span>
                  </h2>
                  <p className="hint">
                    <time dateTime={order.created_at}>{day(order.created_at)}</time>
                  </p>
                  <p>
                    {order.customer_name === null ? (
                      "Name and email deleted"
                    ) : (
                      <>
                        {order.customer_name}
                        <br />
                        <span className="address">{order.customer_email}</span>
                      </>
                    )}
                  </p>
                  <ul className="order-lines">
                    {order.items.map((item, index) => (
                      <li key={index}>
                        <span>
                          {item.quantity} × {item.product_name}
                          {item.variant_label && ` (${item.variant_label})`}
                        </span>
                        <span>{price(item.line_total_minor, order.currency)}</span>
                      </li>
                    ))}
                    <li>
                      <strong>Total</strong>
                      <strong>{price(order.total_minor, order.currency)}</strong>
                    </li>
                  </ul>
                </li>
              ))}
            </ul>
          </>
        )}
      </main>
    </>
  );
}
