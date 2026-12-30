import type { Metadata } from "next";
import Link from "next/link";
import { askOperator, type OperatorAccountDetails } from "@/lib/operator";
import { date, day } from "@/lib/texts";
import { WORKS } from "@/lib/works";
import { OperatorForm, type Field } from "../../OperatorForm";
import { Overview, ProofPage } from "../../Overview";

export const metadata: Metadata = { title: "One account" };

const LIMITS: [string, string][] = [
  ["stores", "Stores"],
  ["online", "Stores online"],
  ["ai", "AI work a month"],
  ["searches", "Searches a month"],
  ["pictures", "Pictures a month"],
];
const REASON: Field = { name: "reason", label: "Reason (the owner sees it)", type: "long", least: 3 };

export default async function OneAccountPage({ params }: { params: Promise<{ account: string }> }) {
  const id = encodeURIComponent((await params).account);
  const found = await askOperator<OperatorAccountDetails>(`/accounts/${id}`);
  if ("needs" in found) return <ProofPage />;
  const one = found.data;
  return (
    <Overview here="Accounts" title={one.email}>
      <p>
        Since {date(one.created_at)}. {one.confirmed ? "The address is confirmed." : "The address is not confirmed."}
        {one.delete_at && ` It will be deleted on ${date(one.delete_at)}.`}
      </p>

      <section className="card" aria-labelledby="stores">
        <h2 id="stores">Stores</h2>
        {one.store_list.length === 0 && <p>None.</p>}
        <ul className="plain-list">
          {one.store_list.map((store) => (
            <li key={store.id}>
              <strong>{store.address ?? "Not published"}</strong>
              <span>
                Made on {date(store.created_at)}.{" "}
                {store.closed_for.length > 0 ? `Closed: ${store.closed_for.join(", ")}.` : store.address ? "Online." : ""}
                {store.blocked && ` Blocked: ${store.blocked}`}
              </span>
              <span><Link href={`/operator/stores/${store.id}`} prefetch={false}>Help with this store, or block it</Link></span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card" aria-labelledby="links">
        <h2 id="links">Make a link for this person</h2>
        <p>Make sure first who it is. Whoever has the link can use it, once.</p>
        <OperatorForm path={`/accounts/${one.id}/link`} more={{ kind: "password" }} button="New password" quiet />
        {!one.confirmed && <OperatorForm path={`/accounts/${one.id}/link`} more={{ kind: "confirm" }} button="Confirm the address" quiet />}
      </section>

      {one.second_step && (
        <section className="card" aria-labelledby="second">
          <h2 id="second">Second step</h2>
          <p>On since {date(one.second_step)}. Remove it only for somebody who has lost the phone and the spare codes, and make sure first who it is. The person gets a message.</p>
          <OperatorForm path={`/accounts/${one.id}/second-step/remove`} fields={[{ ...REASON, label: "Reason (for your record)" }]} button="Remove the second step" danger sure={`Remove it for ${one.email}?`} />
        </section>
      )}

      {one.plan && (
        <section className="card" aria-labelledby="plan">
          <h2 id="plan">Plan</h2>
          <p>“{one.plan.name}”, until {date(one.plan.paid_until)}.{one.plan.stopped && " It has ended, and the stores are offline."}</p>
        </section>
      )}

      <section className="card" aria-labelledby="credits">
        <h2 id="credits">Credits</h2>
        <p><strong>{one.credits.left} are left.</strong>{!one.credits.runs && " No plan runs, so they wait."}</p>
        {one.credits.changes.length > 0 && (
          <ul>
            {one.credits.changes.map((change) => (
              <li key={change.turn}>
                {day(change.at)}: {change.amount > 0 ? `+${change.amount}` : `−${-change.amount}`}, {change.work ? (WORKS[change.work] ?? change.work) : change.what}
                {change.why && ` (${change.why})`}
              </li>
            ))}
          </ul>
        )}
        <OperatorForm
          path={`/accounts/${one.id}/credits`}
          more={{ turn: one.credits.turn }}
          fields={[
            { name: "amount", label: "How many credits", type: "whole", hint: "They last 12 months. Write −50 to take 50 away." },
            { name: "why", label: "Why? (the owner reads it)", type: "long", least: 3 },
          ]}
          button="Give these credits"
          sure={`Change the credits of ${one.email}?`}
        />
      </section>

      <section className="card" aria-labelledby="limits">
        <h2 id="limits">Limits for this person</h2>
        <p>An empty field follows the plan, or the normal limit without a plan. A number here wins over both.</p>
        <OperatorForm
          method="PUT"
          path={`/accounts/${one.id}/limits`}
          fields={LIMITS.map(([name, label]) => ({
            name,
            label,
            type: "number",
            optional: true,
            value: one.limits[name],
            hint: `Normal: ${one.normal[name]}`,
          }))}
          button="Save limits"
        />
      </section>

      <section className="card" aria-labelledby="work">
        <h2 id="work">Last work</h2>
        {one.work.length === 0 && <p>None.</p>}
        <ul>
          {one.work.map((job) => (
            <li key={job.created_at}>
              {day(job.created_at)}: {job.kind.replaceAll("_", " ")}, {job.status.replaceAll("_", " ")}
              {job.error_code && ` (${job.error_code.replaceAll("_", " ")})`}
            </li>
          ))}
        </ul>
      </section>

      <section className="card" aria-labelledby="block">
        <h2 id="block">{one.blocked ? "This account is blocked" : "Block this account"}</h2>
        {one.blocked ? (
          <>
            <p>The reason: {one.blocked}</p>
            <OperatorForm method="DELETE" path={`/accounts/${one.id}/block`} button="Lift the block" />
          </>
        ) : (
          <>
            <p>All its stores go offline, and nothing new can be made. The person can still download their data and delete the account.</p>
            <OperatorForm path={`/accounts/${one.id}/block`} fields={[REASON]} button="Block this account" danger sure={`Block ${one.email}?`} />
          </>
        )}
      </section>
    </Overview>
  );
}
