import Link from "next/link";
import { money, priced } from "@/lib/money";
import { askOperator } from "@/lib/operator";
import { date, day } from "@/lib/texts";
import { OperatorForm, type Field } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";
import { Checkouts, type Checkout } from "./Checkouts";

type Limits = Record<"stores" | "online" | "ai" | "searches" | "pictures", number>;
type OnePlan = {
  id: string;
  name: string;
  state: "offered" | "ended";
  price_minor: number;
  currency: string;
  months: number;
  credits?: number; // for each month
  limits: Limits;
};
type Pack = { credits: number; price_minor: number; currency: string };
type Plans = { plans: OnePlan[]; how_to_pay: string | null; normal: Limits };
type Waiting = {
  id: string;
  buys: "plan" | "credits";
  account_id: string;
  email: string | null;
  name: string;
  price_minor: number;
  currency: string;
  months: number | null; // only of a plan
  reference: string;
  at: string;
  should_say: string;
  used_before: boolean;
};

const limitFields = (limits: Limits): Field[] => [
  { name: "stores", label: "Stores", type: "number", value: limits.stores },
  { name: "online", label: "Stores online", type: "number", value: limits.online },
  { name: "ai", label: "AI work a month", type: "number", value: limits.ai },
  { name: "searches", label: "Searches a month", type: "number", value: limits.searches },
  { name: "pictures", label: "Pictures a month", type: "number", value: limits.pictures },
];
const paidFields = (one?: OnePlan): Field[] => [
  { name: "name", label: "Name", value: one?.name },
  { name: "price_minor", label: "Price", type: "money", hint: "Like 9.99", value: one && money(one.price_minor) },
  { name: "currency", label: "Currency", hint: "Three large letters, like USD", least: 3, value: one?.currency },
  { name: "months", label: "For how many months?", hint: "1 to 12", type: "number", value: one?.months },
  { name: "credits", label: "Credits a month", hint: "They count from the day on which credits begin. Until then, the limits below count.", type: "number", value: one?.credits, optional: true },
];

function whole(one: OnePlan) {
  const { name, limits, price_minor, currency, months, credits } = one;
  return { name, ...limits, price_minor, currency, months, ...(credits && { credits }) };
}

/** What Store Builder costs, whom owners pay, and who has paid. */
export default async function PlansPage() {
  const [found, payments, checkouts, selling] = await Promise.all([
    askOperator<Plans>("/plans"),
    askOperator<Waiting[]>("/plan-payments"),
    askOperator<Checkout[]>("/checkouts"),
    askOperator<{ pack: Pack | null }>("/credits"),
  ]);
  if ("needs" in found || "needs" in payments || "needs" in checkouts || "needs" in selling) return <ProofPage />;
  const { plans, how_to_pay, normal } = found.data;
  const { pack } = selling.data;
  return (
    <Overview here="Plans" title="Plans">
      <section className="card" aria-labelledby="payments">
        <h2 id="payments">Payments to check</h2>
        {payments.data.length === 0 && <p>None.</p>}
        {payments.data.length > 0 && <p>Look into your own account first. Say yes only when the money is really there.</p>}
        <ul className="plain-list">
          {payments.data.map((one) => (
            <li key={one.id}>
              <strong>{priced(one.price_minor, one.currency)} for “{one.name}”{one.months && `, ${one.months} ${one.months === 1 ? "month" : "months"}`}</strong>
              <span><Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>{one.email ?? "A deleted account"}</Link>, {day(one.at)}</span>
              <span className="address">Payment number: {one.reference}. The reason should say {one.should_say}.</span>
              {one.used_before && <span className="notice">This payment number was used before.</span>}
              <OperatorForm path={`/plan-payments/${one.id}`} more={{ decision: "confirmed" }} button="Yes, it has arrived" sure={`Has ${priced(one.price_minor, one.currency)} arrived?`} />
              <OperatorForm path={`/plan-payments/${one.id}`} more={{ decision: "refused" }} fields={[{ name: "why", label: "Why not? (the owner reads it)", type: "long", least: 3 }]} button="It has not arrived" quiet />
            </li>
          ))}
        </ul>
      </section>

      <Checkouts found={checkouts.data} />

      <section className="card" aria-labelledby="how">
        <h2 id="how">Whom owners pay</h2>
        <p>Name, service, and number. Owners read exactly this. Without it, nobody can pay by hand. Store Builder never touches the money.</p>
        <OperatorForm method="PUT" path="/how-to-pay" fields={[{ name: "text", label: "How to pay you", type: "long", value: how_to_pay ?? "", optional: true }]} button="Save" />
      </section>

      <section className="card" aria-labelledby="plans">
        <h2 id="plans">Your plans</h2>
        {plans.length === 0 && <p>None. So Store Builder costs nobody anything, and everything stays as it is.</p>}
        {plans.length > 0 && <p>A change counts from the next payment. What somebody has paid for stays as it was.</p>}
        {plans.map((one) => (
          <details key={one.id}>
            <summary>
              {one.name}: {priced(one.price_minor, one.currency)} for {one.months} {one.months === 1 ? "month" : "months"}{one.credits ? `, ${one.credits} credits a month` : ""}
              {one.state === "ended" && " (not offered any more)"}
            </summary>
            <OperatorForm method="PUT" path={`/plans/${one.id}`} more={{ state: one.state }} fields={[...paidFields(one), ...limitFields(one.limits)]} button="Save this plan" />
            <OperatorForm
              method="PUT"
              path={`/plans/${one.id}`}
              more={{ ...whole(one), state: one.state === "offered" ? "ended" : "offered" }}
              button={one.state === "offered" ? "Do not offer it any more" : "Offer it again"}
              quiet
            />
          </details>
        ))}
      </section>

      <section className="card" aria-labelledby="new">
        <h2 id="new">A new plan</h2>
        <OperatorForm path="/plans" fields={[...paidFields(), ...limitFields(normal)]} button="Offer this plan" />
      </section>

      <section className="card" aria-labelledby="extra">
        <h2 id="extra">Extra credits</h2>
        <p>
          {pack ? `You sell ${pack.credits} credits for ${priced(pack.price_minor, pack.currency)}.` : "You sell none."} Owners can buy them only while
          their plan runs, and only once credits have begun. They last 12 months.
        </p>
        <OperatorForm
          method="PUT"
          path="/credits"
          inside="pack"
          fields={[
            { name: "credits", label: "How many credits", type: "number", value: pack?.credits ?? 500 },
            { name: "price_minor", label: "Price for all of them", type: "money", hint: "Like 5", value: money(pack?.price_minor ?? 500) },
            { name: "currency", label: "Currency for them", hint: "Three large letters. Coins only work with USD.", least: 3, value: pack?.currency ?? "USD" },
          ]}
          button={pack ? "Save this offer" : "Sell them"}
        />
        {pack && <OperatorForm method="PUT" path="/credits" more={{ pack: null }} button="Do not sell any more" quiet />}
      </section>
      <p className="hint">Today is {date(new Date().toISOString())}. The days are counted from the hour in which a plan begins.</p>
    </Overview>
  );
}
