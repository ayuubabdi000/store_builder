import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { priced } from "@/lib/money";
import { askOperator } from "@/lib/operator";
import type { Limits } from "@/lib/servers";
import { date, day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";
import { AddServer } from "./AddServer";
import { LimitsForm } from "./LimitsForm";
import { OwnServers, PowerCard, type Traffic } from "./PowerCard";

export const metadata: Metadata = { title: "Servers" };

type Server = {
  id: string;
  name: string | null;
  address: string | null;
  state: "setting_up" | "testing" | "ready" | "draining" | "lost" | "broken" | "ended";
  trouble: string | null;
  used: number;
  most: number;
  monthly: number | null;
  paid_until: string | null;
  seen_at: string | null;
} & Record<"memory" | "disk" | "load", number | null>;
type Order = {
  id: string;
  kind: "buy" | "renew";
  state: string;
  price: number;
  needed: number;
  total: number | null;
  why: string | null;
  created_at: string;
  approved_by: string | null;
  approved_at: string | null;
  can: ("approve" | "end" | "found" | "again")[]; // what only the operator can do now
};
type Entry = { turn: number; at: string; what: string; amount: number; free_after: number; why?: string; by?: string; can_give_back: boolean };
type Servers = {
  provider: "off" | "pretend" | "hostinger";
  on: boolean;
  missing: string[];
  limits: Limits;
  servers: Server[];
  money: Record<"came_in" | "spent" | "given_back" | "reserved" | "free", number>;
  costs: Record<"each_month" | "this_month", number>;
  orders: Order[];
  waiting: { email: string; at: string; paid: boolean }[];
  unpaid: { email: string; days: number }[]; // full days online that nobody has paid for
  entries: Entry[];
};

const STATES: Record<Server["state"], string> = {
  setting_up: "waits for its script",
  testing: "is being tested",
  ready: "in use",
  draining: "gets no new stores",
  lost: "lost",
  broken: "did not pass its test",
  ended: "ended",
};
const TROUBLES: Record<string, string> = {
  memory: "Its memory is more than 80 percent full, so it gets no new stores.",
  disk: "Its disk is more than 80 percent full, so it gets no new stores.",
  silent: "It has not answered for more than 5 minutes, so it gets no new stores. After 15 minutes, its stores move to free places on other servers. Look at it with your provider.",
  size: "It has less memory than you typed. Add the same address again with the right number.",
  test: "The invented store did not work there. Add the same address again, and run its script once more.",
};
const DECISIONS: Record<string, string> = {
  share: "the share of plan payments",
  tax: "the tax",
  highest_price: "the most for one server",
  highest_month: "the most for one month",
  allowed: "which servers may be bought",
  most_places: "how many stores on one server",
};
const ORDERS: Record<string, string> = {
  waits: "waits for you",
  reserved: "the money is reserved",
  sending: "is being sent",
  paying: "the payment is on its way",
  bought: "bought",
  setting_up: "is being set up",
  testing: "is being tested",
  unclear: "not clear, needs you",
  needs_owner: "needs you",
  done: "done",
  refused: "refused",
  ended: "ended",
};
const ENTRIES: Record<string, string> = {
  in: "From a plan payment",
  by_hand: "Added by you",
  reserved: "Reserved",
  freed: "Not reserved any more",
  spent: "Spent",
  back: "Given back to an owner",
};
const dollars = (cents: number) => priced(cents, "USD");
const words = (all: string[]) => new Intl.ListFormat("en").format(all);

function OneServer({ one, alone }: { one: Server; alone?: string }) {
  const name = one.id === "main" ? "Main server" : (one.name ?? "Server without a name");
  const use = (["memory", "disk", "load"] as const).filter((key) => one[key] !== null);
  const label = { memory: "Memory", disk: "Disk", load: "Processor" };
  return (
    <li>
      <strong>{name}: {STATES[one.state]}</strong>
      <span>{one.used} of {one.most} places for stores are taken</span>
      {alone !== undefined && <span>Only for “{alone}”. No other store goes there.</span>}
      {one.trouble && <span className="notice">{TROUBLES[one.trouble] ?? one.trouble}</span>}
      <span>{use.length > 0 ? use.map((key) => `${label[key]} ${one[key]}%`).join(" · ") : "How full it is, is not known yet."}</span>
      <span className="hint">
        {one.id === "main" ? "Store Builder itself runs here too" : one.address}
        {one.monthly !== null && ` · ${dollars(one.monthly)} a month`}
        {one.paid_until && ` · paid until ${date(one.paid_until)}`}
        {one.seen_at && ` · last answer ${day(one.seen_at)}`}
      </span>
      {one.state === "ready" && <OperatorForm path={`/servers/${one.id}/drain`} button="No new stores here" sure={`${name}: no new store can go there from now on. Stores that are there stay. Is that right?`} quiet />}
      {one.state === "draining" && <OperatorForm path={`/servers/${one.id}/use`} button="Allow new stores again" />}
    </li>
  );
}

/** What only the operator can say. Nothing in here sends an order by itself. */
function OrderButtons({ one }: { one: Order }) {
  const path = `/servers/orders/${one.id}`;
  const renewal = one.kind === "renew";
  const most = dollars(one.needed);
  return (
    <>
      {one.can.includes("approve") && (
        <OperatorForm path={`${path}/approve`} more={{ needed: one.needed }} button={`Yes, ${renewal ? "renew" : "buy"} it for at most ${most}`} sure={`This goes past your limits, for this one order: at most ${most} for ${renewal ? "one more month" : "three months"}. The provider charges the payment method in your account there. ${renewal ? "Renew" : "Buy"} it?`} />
      )}
      {one.can.includes("found") && (
        <>
          <p>Look into your account at the provider. Is there a new server that you did not buy yourself?</p>
          <OperatorForm path={`${path}/found`} fields={[{ name: "provider_id", label: "Yes, and this is its number", type: "number", hint: "Only digits, as your provider names it." }]} button="This is the server" />
        </>
      )}
      {one.can.includes("end") && (
        <OperatorForm
          path={`${path}/end`}
          button={one.state === "waits" ? `No, do not ${renewal ? "renew" : "buy"} it` : `Nothing was ${renewal ? "paid" : "bought"}`}
          sure={renewal ? (one.state === "waits" ? "Then this server and its stores end on the day until which it is paid, unless you renew it yourself. Is that right?" : "Have you looked into your account there? If it was renewed after all, it could be paid twice now. Was really nothing paid?") : one.state === "waits" ? "Then nothing is bought, and you are not asked again for a day. Is that right?" : "Have you looked into your account there? If a server was bought after all, another one could be bought now. Was really nothing bought?"}
          quiet
        />
      )}
      {one.can.includes("again") && (
        <>
          <p>Look at the new server first. It is paid already, so nothing is bought again.</p>
          <OperatorForm path={`${path}/again`} button="Try to set it up again" />
        </>
      )}
    </>
  );
}

/** Servers, the book of money for them, and the operator's limits (010). */
export default async function ServersPage({ searchParams }: { searchParams: Promise<{ before?: string | string[] }> }) {
  const wanted = (await searchParams).before;
  const before = typeof wanted === "string" && /^[1-9]\d{0,8}$/.test(wanted) ? wanted : "";
  const [found, traffic] = await Promise.all([askOperator<Servers>(`/servers${before && `?before=${before}`}`), askOperator<Traffic>("/traffic")]);
  if ("needs" in found || "needs" in traffic) return <ProofPage />;
  const { provider, on, missing, limits, servers, money, costs, orders, waiting, unpaid, entries } = found.data;
  const last = entries.at(-1);
  return (
    <Overview here="Servers" title="Servers">
      {provider === "pretend" && <p className="notice"><strong>This is a trial.</strong> The provider is invented, and nothing is really bought.</p>}
      <section className="card" aria-labelledby="servers">
        <h2 id="servers">Your servers</h2>
        {servers.length === 0 && <p>Your main server appears here once publishing is switched on.</p>}
        <ul className="plain-list">{servers.map((one) => <OneServer key={one.id} one={one} alone={traffic.data.servers.find((its) => its.id === one.id)?.store ?? undefined} />)}</ul>
      </section>

      <OwnServers
        requests={traffic.data.requests}
        servers={servers.filter((one) => one.id !== "main" && one.state === "ready").map((one) => ({ id: one.id, name: one.name ?? one.address ?? "Server", empty: one.used === 0, store: traffic.data.servers.find((its) => its.id === one.id)?.store ?? null }))}
      />
      <PowerCard traffic={traffic.data} />

      {waiting.length > 0 && (
        <section className="card" aria-labelledby="waiting">
          <h2 id="waiting">Owners who wait for room</h2>
          <ul className="plain-list">
            {waiting.map((one) => (
              <li key={one.email}><strong>{one.email}</strong><span>{one.paid ? "Has paid" : "Has not paid yet"}, waits since {day(one.at)}</span></li>
            ))}
          </ul>
        </section>
      )}

      {unpaid.length > 0 && (
        <section className="card" aria-labelledby="unpaid">
          <h2 id="unpaid">Time that nobody has paid for</h2>
          <p>Stores stayed online after the plan had ended. It is only for you to know, and nobody is charged for it.</p>
          <ul className="plain-list">
            {unpaid.map((one) => <li key={one.email}><strong>{one.email}</strong><span>{one.days} {one.days === 1 ? "day" : "days"}</span></li>)}
          </ul>
        </section>
      )}

      <section className="card" aria-labelledby="money">
        <h2 id="money">Money for servers</h2>
        <p>These are notes, and no real money is kept here. You pay the provider yourself.</p>
        <ul className="numbers">
          <li><strong>{dollars(money.free)}</strong> Free</li>
          <li><strong>{dollars(money.reserved)}</strong> Reserved</li>
          <li><strong>{dollars(money.came_in)}</strong> Came in</li>
          <li><strong>{dollars(money.spent)}</strong> Spent</li>
          <li><strong>{dollars(money.given_back)}</strong> Given back</li>
        </ul>
        {money.free < 0 && <p className="notice"><strong>There is less than nothing.</strong> No server can be bought until this is balanced again.</p>}
        <p>
          Your servers cost {dollars(costs.each_month)} a month, as far as their price is known. Spent in this month: {dollars(costs.this_month)}
          {limits.highest_month !== null && ` of at most ${dollars(limits.highest_month)}`}.
        </p>
        <details open={before !== ""}>
          <summary>Every change</summary>
          {entries.length === 0 && <p>None yet.</p>}
          <ul className="plain-list">
            {entries.map((one) => (
              <li key={one.turn}>
                <strong>{ENTRIES[one.what] ?? one.what}: {dollars(one.amount)}</strong>
                {one.why && <span>{one.why}</span>}
                <span className="hint">{day(one.at)} · {dollars(one.free_after)} free afterwards</span>
                {one.can_give_back && <OperatorForm path={`/servers/money/${one.turn}/back`} button="I gave this payment back" sure={`Only this note changes: ${dollars(one.amount)} are taken out of the money for servers. Store Builder sends no money. Have you given the payment back to the owner yourself?`} quiet />}
              </li>
            ))}
          </ul>
          {last && last.turn > 1 && <Link className="pill light" href={`/operator/servers?before=${last.turn}`} prefetch={false}>Older ones</Link>}
        </details>
        <details>
          <summary>Add an amount by hand</summary>
          <p>For example, if you want to pay for a server from your own pocket. Store Builder never uses it without your yes. It cannot be deleted afterwards.</p>
          <OperatorForm
            path="/servers/money"
            more={{ id: randomUUID() }} // the same until the page loads again, so sending twice counts once
            fields={[{ name: "amount", label: "Amount in dollars", type: "money", hint: "Like 25 or 24.99" }, { name: "why", label: "Why?", least: 1 }]}
            button="Add it"
          />
        </details>
      </section>

      <section className="card" aria-labelledby="orders">
        <h2 id="orders">Orders</h2>
        {orders.length === 0 && <p>None.</p>}
        <ul className="plain-list">
          {orders.map((one) => (
            <li key={one.id}>
              <strong>{one.kind === "buy" ? "New server" : "Renewal"}: {ORDERS[one.state] ?? one.state}</strong>
              <span>{one.total === null ? `At most ${dollars(one.needed)}` : `Paid ${dollars(one.total)}, agreed ${dollars(one.needed)}`}</span>
              {one.why && <span>{one.why}</span>}
              <OrderButtons one={one} />
              <span className="hint">{day(one.created_at)}{one.approved_at && ` · allowed by you on ${day(one.approved_at)}`}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card" aria-labelledby="buying">
        <h2 id="buying">Buying servers by itself</h2>
        <p><strong>{on ? "Switched on." : "Switched off. Nothing is bought."}</strong></p>
        {provider === "off" && <p>No provider is connected, so it cannot be switched on yet.</p>}
        {missing.length > 0 && <p className="notice"><strong>Not decided yet:</strong> {words(missing.map((name) => DECISIONS[name] ?? name))}.</p>}
        {on && <OperatorForm method="PUT" path="/servers/switch" more={{ on: false }} button="Switch it off now" />}
        {!on && provider !== "off" && missing.length === 0 && (
          <OperatorForm
            method="PUT"
            path="/servers/switch"
            more={{ on: true }}
            button="Switch it on"
            sure={`Store Builder may then buy servers without asking you each time: at most ${dollars(limits.highest_price ?? 0)} for one, and ${dollars(limits.highest_month ?? 0)} in a month, and only with money that is free here. Switch it on?`}
          />
        )}
        <details>
          <summary>Your limits</summary>
          <p>You decide each of them. Nothing outside of them is bought without your yes. An empty field means “not decided”.</p>
          <LimitsForm limits={limits} on={on} />
        </details>
      </section>

      <section className="card" aria-labelledby="add">
        <h2 id="add">Add a server that you bought</h2>
        <p>You get a script that sets it up. Stores go there only after it has passed a test.</p>
        <details>
          <summary>Add one</summary>
          <AddServer />
        </details>
      </section>
    </Overview>
  );
}
