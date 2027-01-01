import type { Metadata } from "next";
import Link from "next/link";
import { money, priced } from "@/lib/money";
import { askOperator } from "@/lib/operator";
import { date, day } from "@/lib/texts";
import { OperatorForm, type Field } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";
import { Checkouts, type Checkout } from "./Checkouts";

export const metadata: Metadata = { title: "Plans" };

type Limits = Record<"stores" | "online" | "ai" | "searches" | "pictures", number>;
type OnePlan = {
  id: string;
  name: string;
  state: "offered" | "ended";
  price_minor: number;
  currency: string;
  months: number;
  credits?: number; // for each month
  reserved?: number; // stores with reserved power
  limits: Limits;
};
type Pack = { credits: number; price_minor: number; currency: string };
type Selling = { pack: Pack | null; begins: string | null; earliest: string; without_plan: number; example: string | null; stores: { id: string; name: string }[] };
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
  { name: "reserved", label: "Stores with reserved power", hint: "0 means shared power. How much it is, you decide under “Servers”. Until then, nobody can buy it.", type: "number", value: one?.reserved ?? 0 },
];

function whole(one: OnePlan) {
  const { name, limits, price_minor, currency, months, credits, reserved } = one;
  return { name, ...limits, price_minor, currency, months, ...(credits && { credits }), reserved: reserved ?? 0 };
}

/** What Store Builder costs, whom owners pay, and who has paid. */
export default async function PlansPage() {
  const [found, payments, checkouts, selling] = await Promise.all([
    askOperator<Plans>("/plans"),
    askOperator<Waiting[]>("/plan-payments"),
    askOperator<Checkout[]>("/checkouts"),
    askOperator<Selling>("/credits"),
  ]);
  if ("needs" in found || "needs" in payments || "needs" in checkouts || "needs" in selling) return <ProofPage />;
  const { plans, how_to_pay, normal } = found.data;
  const { pack, begins, earliest, without_plan, example, stores } = selling.data;
  const begun = begins !== null && new Date(begins) <= new Date();
  const people = without_plan === 1 ? "1 owner has" : `${without_plan} owners have`;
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
              {one.name}: {priced(one.price_minor, one.currency)} for {one.months} {one.months === 1 ? "month" : "months"}{one.credits ? `, ${one.credits} credits a month` : ""}{one.reserved ? `, reserved power for ${one.reserved}` : ""}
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
        <details open={plans.length === 0}>
          <summary>Write a new plan</summary>
          <OperatorForm path="/plans" fields={[...paidFields(), ...limitFields(normal)]} button="Offer this plan" />
        </details>
      </section>

      <section className="card" aria-labelledby="extra">
        <h2 id="extra">Extra credits</h2>
        <p>
          {pack ? `You sell ${pack.credits} credits for ${priced(pack.price_minor, pack.currency)}.` : "You sell none."} Owners can buy them only while
          their plan runs, and only once credits have begun. They last 12 months.
        </p>
        <details>
          <summary>Change this offer</summary>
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
        </details>
      </section>
      <section className="card" aria-labelledby="day">
        <h2 id="day">The day on which credits begin</h2>
        {begun ? (
          <p>Credits began on {date(begins)}. There is no way back, because people have paid for them.</p>
        ) : (
          <>
            <p>
              {begins ? <strong>Credits begin on {date(begins)}. </strong> : "No day is chosen, so everything stays as it is. "}
              From that day on, AI work and publishing need a paid plan. {people} a store and no plan. Their stores then stay online for as many days as you set under “Servers”.
            </p>
            <p>Owners read about it at once in their workspace. If you have an email service, they also get a message 30, 7, and 1 day before.</p>
            <OperatorForm
              method="PUT"
              path="/credits/day"
              fields={[{ name: "day", label: begins ? "Another day" : "The day", type: "date", hint: `At the earliest ${date(earliest)}. It begins at midnight UTC.`, value: begins?.slice(0, 10) ?? earliest }]}
              button={begins ? "Move it" : "Announce this day"}
              sure="Every owner reads this day at once. Is it right?"
            />
            {begins && <OperatorForm method="DELETE" path="/credits/day" button="Stop it" sure="Then nothing begins, and owners read nothing about it any more. Stop it?" quiet />}
          </>
        )}
      </section>
      <section className="card" aria-labelledby="example">
        <h2 id="example">An example for everybody</h2>
        <p>
          One of your own stores can show people what they would pay for. The page <Link href="/prices" prefetch={false}>Prices</Link> then shows it, together
          with the business idea that you wrote for it, as soon as you have chosen the day above. The front page shows it at once.
        </p>
        <p className="notice">It takes no orders while it is the example, and it uses one of the 6 places for stores on your server.</p>
        {example && <p><strong>Now: {stores.find((one) => one.id === example)?.name ?? "a store that is not online, so nobody sees it"}.</strong></p>}
        {stores.length === 0 ? (
          <p>You have no store that is online. Publish one first.</p>
        ) : (
          <OperatorForm method="PUT" path="/credits/example" fields={[{ name: "store", label: "Your store", options: stores.map((one) => [one.id, one.name]), value: example ?? undefined }]} button="Show this store" sure="It then takes no orders, and everybody can read its business idea. Is that right?" />
        )}
        {example && <OperatorForm method="PUT" path="/credits/example" more={{ store: null }} button="Show no example" quiet />}
      </section>
      <p className="hint">Today is {date(new Date().toISOString())}. The days are counted from the hour in which a plan begins.</p>
    </Overview>
  );
}
