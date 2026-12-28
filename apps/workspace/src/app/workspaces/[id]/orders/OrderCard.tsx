import Link from "next/link";
import { When } from "@/components/When";
import type { ApiResult, Order, OrderState, Step } from "@/lib/api";
import { OrderActions } from "./OrderActions";

export const STATES: Record<OrderState, string> = { new: "New", done: "Done", canceled: "Canceled" };

export const price = (minor: number, currency: string) =>
  new Intl.NumberFormat("en", { style: "currency", currency }).format(minor / 100);

export function StateTag({ state }: { state: OrderState }) {
  return <span className={state === "new" ? "tag new" : "tag"}>{STATES[state]}</span>;
}

export const STEPS: Record<Step, string> = {
  to_pay: "Not paid yet",
  to_check: "Check the payment",
  to_deliver: "To deliver",
  on_the_way: "On the way",
  ready: "Ready to collect",
  delivered: "Delivered",
  canceled: "Canceled",
};
const WAITS: Step[] = ["to_check", "to_deliver"];

export function StepTag({ step }: { step: Step }) {
  return <span className={WAITS.includes(step) ? "tag new" : "tag"}>{STEPS[step]}</span>;
}

/** Of any order: a test has a state, and a real one a step. */
export function PlaceTag({ state, step }: { state: OrderState; step: Step | null }) {
  return step ? <StepTag step={step} /> : <StateTag state={state} />;
}

export function OrderCard({ path, order, changed }: { path: string; order: Order; changed?: (result: ApiResult<Order>) => void }) {
  return (
    <li className="order-card" data-state={order.state}>
      <div>
        <div className="named">
          <h2>
            <Link href={`${path}/orders/${order.number}`} prefetch={false}>Order {order.number}</Link>
          </h2>
          <PlaceTag state={order.state} step={order.real?.step ?? null} />
          {order.real && order.real.to_return_minor > 0 && <span className="tag warn">Money to return</span>}
          {order.real?.requests.some((one) => one.state === "asked") && <span className="tag warn">Asks for help</span>}
        </div>
        <p className="hint">
          <When at={order.created_at} />
        </p>
      </div>
      <div className="bought">
        {order.customer_name === null ? <span className="hint">Details deleted</span> : <strong className="address">{order.customer_name}</strong>}
        <ul className="order-lines">
          {order.items.map((item, index) => (
            <li key={index}>
              {item.quantity} × {item.product_name}
              {item.variant_label && ` (${item.variant_label})`}
            </li>
          ))}
        </ul>
        {order.real && (
          <p className="hint">
            {order.real.delivery.kind === "area" ? `To ${order.real.delivery.name}` : "Collects it"} · {order.real.payment.service || "Cash on delivery"}
          </p>
        )}
      </div>
      <p className="money">{price(order.total_minor, order.currency)}</p>
      {order.real ? (
        <div className="order-does">
          <Link className={WAITS.includes(order.real.step) ? "pill" : "pill light"} href={`${path}/orders/${order.number}`} prefetch={false}>
            {order.real.step === "to_check" ? "Check it" : "Open"}<span className="hidden-label"> order {order.number}</span>
          </Link>
        </div>
      ) : (
        <OrderActions path={path} order={order} changed={changed} />
      )}
    </li>
  );
}
