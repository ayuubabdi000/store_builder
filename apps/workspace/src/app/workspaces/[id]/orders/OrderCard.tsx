import Link from "next/link";
import { When } from "@/components/When";
import type { ApiResult, Order, OrderState } from "@/lib/api";
import { OrderActions } from "./OrderActions";

export const STATES: Record<OrderState, string> = { new: "New", done: "Done", canceled: "Canceled" };

export const price = (minor: number, currency: string) =>
  new Intl.NumberFormat("en", { style: "currency", currency }).format(minor / 100);

export function StateTag({ state }: { state: OrderState }) {
  return <span className={state === "new" ? "tag new" : "tag"}>{STATES[state]}</span>;
}

export function OrderCard({ path, order, changed }: { path: string; order: Order; changed?: (result: ApiResult<Order>) => void }) {
  return (
    <li className="order-card" data-state={order.state}>
      <div>
        <div className="named">
          <h2>
            <Link href={`${path}/orders/${order.number}`} prefetch={false}>Order {order.number}</Link>
          </h2>
          <StateTag state={order.state} />
        </div>
        <p className="hint">
          <When at={order.created_at} />
        </p>
      </div>
      <div className="bought">
        {order.customer_name === null ? <span className="hint">Name and email deleted</span> : <strong className="address">{order.customer_name}</strong>}
        <ul className="order-lines">
          {order.items.map((item, index) => (
            <li key={index}>
              {item.quantity} × {item.product_name}
              {item.variant_label && ` (${item.variant_label})`}
            </li>
          ))}
        </ul>
      </div>
      <p className="money">{price(order.total_minor, order.currency)}</p>
      <OrderActions path={path} order={order} changed={changed} />
    </li>
  );
}
