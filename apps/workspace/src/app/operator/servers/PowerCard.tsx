import { priced } from "@/lib/money";
import { date, day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";

export type Traffic = {
  copies: number | null; // how much "reserved" is
  sold: number;
  waiting: number; // paid for, and not chosen or not there yet
  reserved: (string | null)[];
  last_line: string | null;
  busiest: { name: string | null; reserved: boolean; pages: number; kept: number; made_ms: number; waited: number }[];
  asked: { email: string; at: string }[];
  servers: { id: string; store: string | null }[];
  requests: {
    id: string;
    store: string | null;
    waits: boolean;
    state: "asked" | "offered" | "paid" | "given" | "refused" | "ended";
    created_at: string;
    price_minor?: number;
    currency?: string;
    months?: number;
    reference?: string;
    until?: string;
    why?: string;
  }[];
};
type Free = { id: string; name: string; empty: boolean; store: string | null };

const STATES: Record<Traffic["requests"][number]["state"], string> = {
  asked: "waits for your price",
  offered: "has your price",
  paid: "has paid, and waits for the server",
  given: "has its server",
  refused: "refused",
  ended: "ended",
};
const NO_NAME = "A store that is gone";

/** How much "reserved" is, and which stores are busy (015). */
export function PowerCard({ traffic }: { traffic: Traffic }) {
  const { copies, sold, waiting, reserved, last_line, busiest, asked } = traffic;
  return (
    <section className="card" aria-labelledby="power">
      <h2 id="power">Power of stores</h2>
      <p>
        {copies === null
          ? "You have not decided yet how much reserved power is. Until then, nobody can buy it."
          : `A store with reserved power runs as ${copies} copies, and takes ${copies} places.`}{" "}
        {sold > 0 && `Sold for ${sold} ${sold === 1 ? "store" : "stores"}.`}{" "}
        {waiting > 0 && `${waiting} of them ${waiting === 1 ? "has" : "have"} no power yet: the owner has not chosen a store, the store is offline, or there is no room.`}
      </p>
      {reserved.length > 0 && <p>With reserved power: {reserved.map((one) => one ?? NO_NAME).join(", ")}.</p>}
      <p>{last_line ? `Somebody last had to wait in line on ${day(last_line)}.` : "Nobody had to wait in line in the last 7 days."}</p>
      <h3>Busiest stores of the last hour</h3>
      {busiest.length === 0 && <p>None. This is counted only while TRAFFIC is switched on.</p>}
      <ul className="plain-list">
        {busiest.map((one, turn) => (
          <li key={`${turn}${one.name}`}>
            <strong>{one.name ?? NO_NAME}</strong>
            <span>{one.pages} pages{one.waited > 0 && `, and ${one.waited} times somebody had to wait`}</span>
          </li>
        ))}
      </ul>
      {asked.length > 0 && (
        <>
          <h3>Owners who want reserved power</h3>
          <ul className="plain-list">{asked.map((one) => <li key={one.email}><strong>{one.email}</strong><span>Asked on {day(one.at)}</span></li>)}</ul>
        </>
      )}
      <details>
        <summary>Decide how much reserved power is</summary>
        <p>It counts for every store with reserved power, also for those that have it already. Choose it after the traffic test on a real server, and switch TRAFFIC on first.</p>
        <OperatorForm method="PUT" path="/traffic" fields={[{ name: "copies", label: "How many copies of such a store run", hint: "2 to 8", type: "number", value: copies ?? undefined }]} button="Save" sure="From now on, every store with reserved power takes so many places. Is that right?" />
      </details>
    </section>
  );
}

/** Requests for a server that only one store uses. Nothing here buys a server. */
export function OwnServers({ requests, servers }: { requests: Traffic["requests"]; servers: Free[] }) {
  if (requests.length === 0) return null;
  return (
    <section className="card" aria-labelledby="own-servers">
      <h2 id="own-servers">A server for one store alone</h2>
      <p>Buy a server only after the payment has arrived. Then add it below, and give it to the store here.</p>
      <ul className="plain-list">{requests.map((one) => <Request key={one.id} one={one} servers={servers.filter((its) => its.empty || (its.store !== null && its.store === one.store))} />)}</ul>
    </section>
  );
}

function Request({ one, servers }: { one: Traffic["requests"][number]; servers: Free[] }) {
  const path = `/server-requests/${one.id}`;
  const price = one.price_minor && one.currency ? `${priced(one.price_minor, one.currency)} for ${one.months} ${one.months === 1 ? "month" : "months"}` : "";
  const open = one.state === "asked" || (one.state === "offered" && !one.reference);
  return (
    <li>
      <strong>{one.store ?? NO_NAME}: {STATES[one.state]}</strong>
      <span>{[price, one.until && `paid until ${date(one.until)}`, `asked on ${day(one.created_at)}`].filter(Boolean).join(" · ")}</span>
      {one.why && <span>{one.why}</span>}
      {open && (
        <details open={one.state === "asked"}>
          <summary>{one.state === "asked" ? "Answer" : "Change the price, or say no"}</summary>
          <OperatorForm
            path={`${path}/offer`}
            fields={[
              { name: "price_minor", label: "Price for all months", type: "money", hint: "Like 120 or 99.99. It has to cover the server." },
              { name: "currency", label: "Currency", hint: "Three large letters, like USD", least: 3, value: one.currency ?? "USD" },
              { name: "months", label: "For how many months?", hint: "1 to 12", type: "number", value: one.months ?? 3 },
            ]}
            button={one.state === "asked" ? "Send this price" : "Change the price"}
          />
          <OperatorForm path={`${path}/refuse`} fields={[{ name: "why", label: "Why not? (the owner reads it)", type: "long", least: 3 }]} button="Say no" quiet />
        </details>
      )}
      {one.state === "offered" && one.reference && (
        <>
          <span className="address">Payment number: {one.reference}</span>
          <OperatorForm path={`${path}/payment`} more={{ decision: "confirmed" }} button="Yes, it has arrived" sure={`Has ${price} arrived?`} />
          <OperatorForm path={`${path}/payment`} more={{ decision: "refused" }} fields={[{ name: "why", label: "Why not? (the owner reads it)", type: "long", least: 3 }]} button="It has not arrived" quiet />
        </>
      )}
      {one.state === "paid" && (servers.length === 0 ? (
        <p>You have no empty server. Buy one, and add it below. It must pass its test first.</p>
      ) : (
        <OperatorForm path={`${path}/give`} fields={[{ name: "server_id", label: "Which server?", options: servers.map((its) => [its.id, its.name]) }]} button="Give it to this store" sure="From now on, no other store goes there. Is that right?" />
      ))}
    </li>
  );
}
