import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { When } from "@/components/When";
import type { OneOrder } from "@/lib/api";
import { priced } from "@/lib/money";
import { load, requireUser } from "@/lib/session";
import { date } from "@/lib/texts";
import { ForgetButton } from "../ForgetButton";
import { OrderActions } from "../OrderActions";
import { StateTag } from "../OrderCard";
import { RealOrder } from "./RealOrder";

type Props = { params: Promise<{ id: string; number: string }> };
const HAPPENED = { new: "Put back to new", done: "Marked as done", canceled: "Canceled" };
const THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: `Order ${(await params).number}` };
}

export default async function OrderPage({ params }: Props) {
  await requireUser();
  const { id, number } = await params;
  if (!/^\d{1,9}$/.test(number)) notFound();
  const path = `/workspaces/${encodeURIComponent(id)}`;
  const order = await load<OneOrder>(`${path}/orders/${number}`);
  if (order.real) return <RealOrder path={path} order={order} real={order.real} />;
  const money = (minor: number) => priced(minor, order.currency);
  return (
    <main className="page products-page">
      <Link className="back" href={`${path}/orders`}>All orders</Link>
      <div className="named">
        <h1>Order {order.number}</h1>
        <StateTag state={order.state} />
      </div>
      <p><When at={order.created_at} />. A test: nobody paid, and nothing needs to be shipped.</p>
      <div className="two">
        <section className="card" aria-labelledby="products">
          <h2 id="products">Products</h2>
          <table className="bill">
            <thead>
              <tr><th scope="col">Product</th><th scope="col">Pieces</th><th scope="col">Price</th></tr>
            </thead>
            <tbody>
              {order.items.map((item, index) => (
                <tr key={index}>
                  <th scope="row">
                    {item.product_name}
                    {item.variant_label && ` (${item.variant_label})`}
                  </th>
                  <td>{item.quantity}</td>
                  <td>{money(item.line_total_minor)}</td>
                </tr>
              ))}
              {order.code && (
                <tr><th scope="row" colSpan={2}>Discount with {order.code}</th><td>−{money(order.discount_minor)}</td></tr>
              )}
            </tbody>
            <tfoot>
              <tr><th scope="row" colSpan={2}>Total</th><td>{money(order.total_minor)}</td></tr>
            </tfoot>
          </table>
          <OrderActions path={path} order={order} />
        </section>
        <div>
          <section className="card" aria-labelledby="shopper">
            <h2 id="shopper">Shopper</h2>
            {order.customer_name === null ? (
              <p>Name and email deleted. The order stays.</p>
            ) : (
              <>
                <p className="address">
                  <strong>{order.customer_name}</strong>
                  <br />
                  <a href={`mailto:${order.customer_email}`}>{order.customer_email}</a>
                </p>
                <p className="hint">Deleted by itself on {date(new Date(Date.parse(order.created_at) + THIRTY_DAYS).toISOString())}.</p>
                <div className="does">
                  <Link className="pill light" href={`${path}/customers/${order.number}`} prefetch={false}>See this customer</Link>
                  <ForgetButton path={path} number={order.number} />
                </div>
              </>
            )}
          </section>
          <section className="card" aria-labelledby="happened">
            <h2 id="happened">What happened</h2>
            <ol className="story">
              <li><strong>Ordered</strong><br /><span className="hint"><When at={order.created_at} /></span></li>
              {order.state_changed_at && (
                <li><strong>{HAPPENED[order.state]}</strong><br /><span className="hint"><When at={order.state_changed_at} /></span></li>
              )}
            </ol>
          </section>
        </div>
      </div>
    </main>
  );
}
