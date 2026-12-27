import type { Metadata } from "next";
import Link from "next/link";
import { Icon } from "@/components/Icon";
import type { Orders } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { day } from "@/lib/texts";
import { ForgetButton } from "./ForgetButton";

export const metadata: Metadata = { title: "Test orders" };

const PAGE = 25;

const price = (minor: number, currency: string) =>
  new Intl.NumberFormat("en", { style: "currency", currency }).format(minor / 100);

/** Nothing here changes an order. Only the details of a shopper can be deleted. */
type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ page?: string }> };

export default async function OrdersPage({ params, searchParams }: Props) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const page = Math.max(1, Number.parseInt((await searchParams).page ?? "1", 10) || 1);
  const { total, orders } = await load<Orders>(`${path}/orders?page=${Math.min(page, 10_000)}`);
  return (
    <main className="page products-page">
      <h1>Test orders</h1>
      <p className="success with-icon">
        <Icon name="orders" />
        <span>
          <strong>Every order is a test.</strong> Nobody paid, and nothing needs to be shipped. Names and email
          addresses are deleted after 30 days.
        </span>
      </p>
      {total === 0 ? (
        <p className="empty">
          There are no orders yet. Shoppers can place test orders once your store is{" "}
          <Link href={`${path}/deploy`}>published</Link>.
        </p>
      ) : (
        <>
          <p className="hint">
            {total === 1 ? "1 order" : `${total} orders`}
            {total > PAGE && `, page ${page} of ${Math.ceil(total / PAGE)}`}
          </p>
          {/* The roles stay when a phone shows each row as a block. */}
          <div className="orders-box">
            <table className="orders" role="table">
              <thead role="rowgroup">
                <tr role="row">
                  {["Order", "Shopper", "Products", "When", "Total"].map((name) => (
                    <th key={name} scope="col" role="columnheader">{name}</th>
                  ))}
                </tr>
              </thead>
              <tbody role="rowgroup">
                {orders.map((order) => (
                  <tr key={order.number} role="row">
                    <th scope="row" role="rowheader">
                      Order {order.number} <span className="tag">Test</span>
                    </th>
                    <td role="cell">
                      {order.customer_name === null ? (
                        <span className="hint">Name and email deleted</span>
                      ) : (
                        <>
                          <strong>{order.customer_name}</strong>
                          <br />
                          <span className="address">{order.customer_email}</span>
                          <br />
                          <ForgetButton path={path} number={order.number} />
                        </>
                      )}
                    </td>
                    <td role="cell">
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
                      </ul>
                    </td>
                    <td role="cell">
                      <time dateTime={order.created_at}>{day(order.created_at)}</time>
                    </td>
                    <td role="cell" className="total">
                      <strong>{price(order.total_minor, order.currency)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {total > PAGE && (
            <nav className="actions" aria-label="Pages">
              {page > 1 && <Link className="pill light" href={`${path}/orders?page=${page - 1}`}>Newer orders</Link>}
              {page * PAGE < total && <Link className="pill light" href={`${path}/orders?page=${page + 1}`}>Older orders</Link>}
            </nav>
          )}
        </>
      )}
    </main>
  );
}
