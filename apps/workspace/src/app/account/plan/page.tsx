import type { Metadata } from "next";
import { Frame } from "@/components/Frame";
import { RoomNote } from "@/components/RoomNote";
import type { Account, Plan, Power, WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { priced } from "@/lib/money";
import { load, openPrices, requireUser } from "@/lib/session";
import { CheckoutCard } from "./CheckoutCard";
import { GoOn } from "./GoOn";
import { PlanWork } from "./PlanWork";
import { PowerWork } from "./PowerWork";
import { ReadyStore } from "./ReadyStore";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.plan.title });

export default async function PlanPage() {
  const user = await requireUser();
  const [plan, power, stores, account, prices, { language, t }] = await Promise.all([
    load<Plan>("/account/plan"),
    load<Power>("/account/power"),
    load<WorkspaceListItem[]>("/workspaces"),
    load<Account>("/account"),
    openPrices(),
    thisLanguage(),
  ]);
  const words = t.plan;
  const values = {
    name: plan.name ?? "",
    date: plan.paid_until ? dayIn(language, plan.paid_until) : "",
    offline: plan.offline_at ? dayIn(language, plan.offline_at) : "",
  };
  return (
    <Frame user={user} stores={stores} language={language} title="Your plan">
      <main className="page products-page slim" lang={language}>
        <h1>{words.title}</h1>
        <p>{fill(plan.credits_on && (plan.state === "none" || plan.state === "late") ? words.withCredits[plan.state] : words[plan.state], values)}</p>
        {plan.credits_from && (
          <section className="card" aria-labelledby="changes">
            <h2 id="changes">{fill(t.credits.changesTitle, { date: dayIn(language, plan.credits_from) })}</h2>
            <ul>{t.credits.changes.map((one) => <li key={one}>{one}</li>)}</ul>
          </section>
        )}
        {plan.checkout && <CheckoutCard key={plan.checkout.id} checkout={plan.checkout} language={language} />}
        {plan.idea && (plan.credits_on || plan.state === "runs") && (
          <GoOn idea={plan.idea} runs={plan.state === "runs"} price={plan.credits_on ? prices?.work.create_store : undefined} language={language} />
        )}
        {plan.ready && (plan.credits_on || plan.state === "runs") && <ReadyStore ready={plan.ready} runs={plan.state === "runs"} words={words.ready} />}
        <RoomNote plan={plan} mail={account.mail} language={language} />
        <PlanWork plan={plan} look={prices?.work.edit_store} language={language} />
        {power.possible && power.stores.length > 0 && (plan.state !== "none" || power.stores.some((one) => one.server)) && <PowerWork power={power} reason={plan.reason} language={language} />}
        {plan.payments.length > 0 && (
          <section className="card" aria-labelledby="payments">
            <h2 id="payments">{words.before}</h2>
            <ul className="plain-list">
              {plan.payments.map((one) => (
                <li key={one.at}>
                  <strong>{one.name}, {priced(one.price_minor, one.currency)}</strong>
                  <span>{dayIn(language, one.at)}, {one.reference}: {words.states[one.state]}</span>
                  {one.why && <span className="address">{fill(words.why, { why: one.why })}</span>}
                </li>
              ))}
            </ul>
          </section>
        )}
      </main>
    </Frame>
  );
}
