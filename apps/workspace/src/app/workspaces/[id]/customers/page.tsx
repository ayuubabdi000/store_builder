import type { Metadata } from "next";
import Link from "next/link";
import { Icon } from "@/components/Icon";
import { When } from "@/components/When";
import type { Customers } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { price } from "../orders/OrderCard";

export const metadata: Metadata = { title: "Customers" };

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ page?: string }> };
const PAGE = 25;

const initials = (name: string) => name.trim().split(/\s+/).slice(0, 2).map((word) => [...word][0]?.toUpperCase()).join("");

export default async function CustomersPage({ params, searchParams }: Props) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const page = Math.min(Math.max(1, Number.parseInt((await searchParams).page ?? "1", 10) || 1), 10_000);
  const { total, customers, without_details: without } = await load<Customers>(`${path}/customers?page=${page}`);
  const real = customers.some((one) => !one.is_test);
  const last = Math.max(1, Math.ceil(total / PAGE));
  return (
    <main className="page products-page">
      <h1>Customers</h1>
      <p>
        {real
          ? "Everybody whose details are still here. They are deleted 30 days after an order has ended, as every store promises its shoppers. Only paid orders are part of the sums."
          : "Everybody who ordered in the last 30 days. After that, names and email addresses are deleted, as every store promises its shoppers. Canceled orders are not part of the sums."}
      </p>
      {!real && (
        <p className="success with-icon">
          <Icon name="orders" />
          <span><strong>Every order is a test.</strong> Nobody paid, and nothing needs to be shipped.</span>
        </p>
      )}
      {customers.length === 0 ? (
        <p className="empty">
          {without > 0 ? "Nobody ordered in the last 30 days." : "Nobody has ordered yet. Shoppers appear here after their first test order."}
        </p>
      ) : (
        <ul className="rows people">
          {customers.map((one) => (
            <li key={one.order} className="row person">
              <span className="face" aria-hidden="true">{initials(one.name)}</span>
              <div>
                <h2><Link href={`${path}/customers/${one.order}`} prefetch={false}>{one.name}</Link></h2>
                <p className="hint address">{one.phone ?? one.email}{real && one.is_test && " (test)"}</p>
              </div>
              <p>
                {one.orders === 1 ? "1 order" : `${one.orders} orders`} · <strong>{price(one.total_minor, one.currency)}</strong>
                <br />
                <span className="hint">Last on <When at={one.last_at} /></span>
              </p>
            </li>
          ))}
        </ul>
      )}
      {last > 1 && (
        <nav className="pages" aria-label="Pages">
          {page > 1 ? <Link className="pill light" href={`${path}/customers?page=${page - 1}`}>Newer customers</Link> : <span />}
          <span>Page {page} of {last}</span>
          {page < last ? <Link className="pill light" href={`${path}/customers?page=${page + 1}`}>Older customers</Link> : <span />}
        </nav>
      )}
      {without > 0 && (
        <p className="hint without">{without === 1 ? "1 order no longer has a name." : `${without} orders no longer have a name.`}</p>
      )}
    </main>
  );
}
