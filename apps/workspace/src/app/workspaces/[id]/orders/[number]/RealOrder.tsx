import Link from "next/link";
import { When } from "@/components/When";
import type { HelpRequest, OneOrder, RealPart } from "@/lib/api";
import { priced } from "@/lib/money";
import { date } from "@/lib/texts";
import { ForgetButton } from "../ForgetButton";
import { STEPS, StepTag } from "../OrderCard";
import { MoneyBack } from "./MoneyBack";
import { HelpAnswer } from "./HelpAnswer";
import { ShopperLink } from "./ShopperLink";
import { StepActions } from "./StepActions";

const ENDED = ["delivered", "canceled"];
const REASONS: Record<HelpRequest["reason"], string> = {
  not_arrived: "It did not arrive",
  damaged: "Something is damaged",
  wrong: "It is the wrong product",
  not_wanted: "The shopper wants to give it back",
};

/** Nobody paid in time. The money can still come later. */
const endedByItself = (real: RealPart) => real.step === "canceled" && real.steps.at(-1)!.by === "time";

/** What happened, in the order that it did, and who did it. */
function story(real: RealPart) {
  return real.steps.map((one, index) => {
    const before = real.steps[index - 1]?.step;
    let what = STEPS[one.step];
    if (index === 0) what = "Ordered";
    else if (one.step === "to_check") what = before === "to_check" ? "Payment number changed" : "Payment number entered";
    else if (one.step === "to_pay") what = "You could not find the payment";
    else if (one.step === "to_deliver") {
      what = before === "to_pay" || before === "to_check" || before === "canceled" ? "You received the money" : "Put back: to deliver";
    } else if (one.step === "canceled" && one.by === "time") what = "Ended by itself, because nobody paid";
    const who = { shopper: "By the shopper", owner: one.who && one.who !== "you" ? `By ${one.who}` : "By you", time: "By itself" }[one.by];
    return { ...one, what, who };
  });
}

/** A real order: what to do now, whom it goes to, what was paid, and everything that happened. */
export function RealOrder({ path, order, real }: { path: string; order: OneOrder; real: RealPart }) {
  const money = (minor: number) => priced(minor, order.currency);
  const { payment, delivery } = real;
  const helping = real.requests.some((one) => one.state === "asked" || one.state === "accepted");
  return (
    <main className="page products-page">
      <Link className="back" href={`${path}/orders`}>All orders</Link>
      <div className="named">
        <h1>Order {order.number}</h1>
        <StepTag step={real.step} />
      </div>
      <p><When at={order.created_at} /></p>
      <div className="two">
        <div>
          {[...real.requests].reverse().map((one) => (
            <section key={one.id} className="card" aria-labelledby={`help-${one.id}`}>
              <h2 id={`help-${one.id}`}>{REASONS[one.reason]}</h2>
              <p>
                <strong>{one.items.map((item) => `${item.quantity} × ${item.product_name}${item.variant_label && ` (${item.variant_label})`}`).join(", ")}</strong>
                <br />
                <span className="hint">The shopper wrote this on <When at={one.at} />.</span>
              </p>
              {one.text && <p className="address lines">“{one.text}”</p>}
              {one.photos.length > 0 && (
                <ul className="photos">
                  {one.photos.map((id, index) => (
                    <li key={id}>
                      <a href={`/api/v1${path}/orders/${order.number}/photos/${id}`} target="_blank" rel="noreferrer">
                        <img src={`/api/v1${path}/orders/${order.number}/photos/${id}`} alt={`Photo ${index + 1} from the shopper`} loading="lazy" />
                      </a>
                    </li>
                  ))}
                </ul>
              )}
              <HelpAnswer path={path} order={order} request={one} currency={order.currency} owed={real.to_return_minor > 0} />
            </section>
          ))}
          <section className="card" aria-labelledby="next">
            <h2 id="next">What to do now</h2>
            <Now order={order} real={real} money={money} />
            {order.same_reference.length > 0 && (
              <p className="notice">
                <strong>Be careful.</strong> The same payment number is also in{" "}
                {order.same_reference.map((number, index) => (
                  <span key={number}>
                    {index > 0 && ", "}
                    <Link href={`${path}/orders/${number}`} prefetch={false}>order {number}</Link>
                  </span>
                ))}
                . One payment is only enough for one order.
              </p>
            )}
            <StepActions path={path} order={order} real={real} />
          </section>
          {endedByItself(real) && !real.paid && (
            <MoneyBack path={path} number={order.number} revision={order.revision} late={order.currency} />
          )}
          {real.to_return_minor > 0 && (
            <MoneyBack path={path} number={order.number} revision={order.revision} sum={money(real.to_return_minor)} />
          )}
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
                <tr>
                  <th scope="row" colSpan={2}>{delivery.kind === "area" ? `Delivery to ${delivery.name}` : "Collecting"}</th>
                  <td>{delivery.price_minor ? money(delivery.price_minor) : "Free"}</td>
                </tr>
              </tbody>
              <tfoot>
                <tr><th scope="row" colSpan={2}>Total</th><td>{money(order.total_minor)}</td></tr>
              </tfoot>
            </table>
          </section>
        </div>
        <div>
          <section className="card" aria-labelledby="shopper">
            <h2 id="shopper">Shopper</h2>
            {order.customer_name === null ? (
              <p>All details about this person are deleted. The order stays.</p>
            ) : (
              <>
                <p className="address">
                  <strong>{order.customer_name}</strong>
                  <br />
                  <a href={`tel:${real.customer_phone}`}>{real.customer_phone}</a>
                  {order.customer_email && <><br /><a href={`mailto:${order.customer_email}`}>{order.customer_email}</a></>}
                </p>
                {order.mail_silent && <p className="notice"><strong>Our email did not arrive.</strong> Please call.</p>}
                <p className="address lines">
                  {delivery.kind === "area" ? `${delivery.name}\n${real.customer_address}` : `Collects it: ${delivery.name}`}
                  {delivery.time && `\n${delivery.time}`}
                </p>
                <p className="hint">
                  {ENDED.includes(real.step) && !helping
                    ? `Deleted by itself on ${date(real.details_until!)}.`
                    : "Deleted by itself 30 days after the order has ended."}
                </p>
                <div className="does">
                  <Link className="pill light" href={`${path}/customers/${order.number}`} prefetch={false}>See this customer</Link>
                  {ENDED.includes(real.step) && !helping && <ForgetButton path={path} number={order.number} />}
                </div>
                <ShopperLink path={path} number={order.number} />
              </>
            )}
          </section>
          <section className="card" aria-labelledby="payment">
            <h2 id="payment">Payment</h2>
            <dl className="facts">
              <div><dt>How</dt><dd>{payment.service || "Cash on delivery"}</dd></div>
              {payment.number && <div><dt>To</dt><dd>{payment.number}, {payment.name}</dd></div>}
              {payment.reference && <div><dt>Payment number</dt><dd>{payment.reference}</dd></div>}
              <div><dt>Arrived</dt><dd>{payment.arrived_minor === null ? "Not confirmed" : money(payment.arrived_minor)}</dd></div>
              {real.missing_minor > 0 && <div><dt>Missing</dt><dd>{money(real.missing_minor)}</dd></div>}
              {real.to_return_minor > 0 && <div><dt>Must go back</dt><dd>{money(real.to_return_minor)}</dd></div>}
              {payment.returned_at && (
                <div><dt>You sent back</dt><dd>{money(payment.returned_minor)}, <When at={payment.returned_at} />{payment.returned_note && `. ${payment.returned_note}`}</dd></div>
              )}
            </dl>
          </section>
          {real.answer && (
            <section className="card" aria-labelledby="was">
              <h2 id="was">How was it?</h2>
              <p><strong>{real.answer.good ? "Good" : "Not good"}</strong>, <When at={real.answer.at} /></p>
              {real.answer.text && <p className="address lines">“{real.answer.text}”</p>}
              <p className="hint">Only you see this.</p>
            </section>
          )}
          <section className="card" aria-labelledby="happened">
            <h2 id="happened">What happened</h2>
            <ol className="story">
              {story(real).map((one, index) => (
                <li key={index}>
                  <strong>{one.what}</strong>
                  <br />
                  <span className="hint">{one.who}, <When at={one.at} /></span>
                  {one.note && <><br /><span className="address">“{one.note}”</span></>}
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>
    </main>
  );
}

function Now({ order, real, money }: { order: OneOrder; real: RealPart; money: (minor: number) => string }) {
  const { payment, step, delivery } = real;
  const total = money(order.total_minor);
  if (step === "to_pay") {
    return (
      <p>
        The shopper has not paid yet, or has not written the payment number.
        {real.pay_until && <> We told them that you keep it until <When at={real.pay_until} />.</>}
      </p>
    );
  }
  if (step === "to_check") {
    return (
      <>
        <p>Look into your own {payment.service} account. Is this payment there?</p>
        <dl className="facts big">
          <div><dt>Amount</dt><dd>{total}</dd></div>
          <div><dt>Payment number</dt><dd>{payment.reference ?? "Deleted"}</dd></div>
          <div><dt>Written</dt><dd><When at={payment.reported_at!} />{payment.reference_changed && ". It was changed."}</dd></div>
        </dl>
      </>
    );
  }
  const cash = payment.kind === "cash" && !real.paid ? ` The shopper pays ${total} in cash.` : "";
  if (step === "to_deliver") {
    return <p>{delivery.kind === "area" ? `Bring it to ${delivery.name}.` : "Prepare it, so that the shopper can collect it."}{cash}</p>;
  }
  if (step === "on_the_way") return <p>It is on the way to {delivery.name}.{cash}</p>;
  if (step === "ready") return <p>The shopper can collect it.{cash}</p>;
  const asked = real.requests.some((one) => one.state === "asked");
  if (step === "delivered" && (asked || real.requests.some((one) => one.state === "accepted")))
    return <p>{asked ? "Answer the shopper’s request above." : "Bring the shopper’s request above to its end."}</p>;
  if (step === "delivered") {
    return <p>{real.paid ? "Nothing. It is delivered and paid." : `It is delivered, but not paid. If ${total} arrives later, put it one step back, and then choose “Delivered” again.`}</p>;
  }
  if (endedByItself(real) && !real.paid) {
    return (
      <p>
        Nothing. It ended by itself, because nobody paid in time, and its pieces are free again.
        {real.choices.includes("to_deliver") && " If the money came late, you can still take the order up again."}
      </p>
    );
  }
  return <p>{real.to_return_minor > 0 ? "The shopper paid. Send the money back." : "Nothing. It is canceled."}</p>;
}
