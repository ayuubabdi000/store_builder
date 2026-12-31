import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { OneCustomer } from "@/lib/api";
import { priced } from "@/lib/money";
import { load, requireUser } from "@/lib/session";
import { OrderCard } from "../../orders/OrderCard";
import { ForgetCustomer } from "./ForgetCustomer";

// Without the name, because browsers keep the titles of pages in their history.
export const metadata: Metadata = { title: "One customer" };

export default async function CustomerPage({ params }: { params: Promise<{ id: string; number: string }> }) {
  await requireUser();
  const { id, number } = await params;
  if (!/^\d{1,9}$/.test(number)) notFound();
  const path = `/workspaces/${encodeURIComponent(id)}`;
  const { customer, orders } = await load<OneCustomer>(`${path}/customers/${number}`);
  const count = customer.orders === 1 ? "1 order" : `${customer.orders} orders`;
  return (
    <main className="page products-page">
      <Link className="back" href={`${path}/customers`}>All customers</Link>
      <h1>{customer.name}</h1>
      <p className="address">
        {customer.phone && <><a href={`tel:${customer.phone}`}>{customer.phone}</a>. </>}
        {customer.email && <><a href={`mailto:${customer.email}`}>{customer.email}</a>. </>}
        {count}, {priced(customer.total_minor, customer.currency)} in all,{" "}
        {customer.is_test ? "without canceled ones. All of them are tests: nobody paid." : "without unpaid and canceled ones."}
      </p>
      <ul className="order-cards">
        {orders.map((order) => <OrderCard key={order.number} path={path} order={order} />)}
      </ul>
      <ForgetCustomer path={path} number={customer.order} orders={customer.orders} />
    </main>
  );
}
