import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Emails" };

type Numbers = Record<"sent" | "arrived" | "bounced" | "spam" | "failed" | "unknown", number>;
type Mail = {
  service: "off" | "pretend" | "smtp" | "lettr";
  reports: boolean;
  day: { used: number; limit: number };
  month: { used: number; limit: number };
  waiting: number;
  wrong_since: string | null;
  waits_until: string | null;
  kinds: ({ kind: string } & Numbers)[];
  still_blocked: { account_id: string; email: string }[];
  newsletters: "on" | "off";
  news_stores: { address: string; state: "allowed" | "stopped" }[];
};
const NAMES: Record<string, string> = {
  confirm: "Confirm an address",
  password: "New password",
  new_email: "New address",
  join: "Finish a sign-up",
  known: "Has an account already",
  order_step: "Order, to the shopper",
  new_order: "New order, to the owner",
  new_orders: "New orders together",
  delete_store: "Delete a store at once",
  news: "Newsletter",
  news_confirm: "Confirm a newsletter",
  stock: "Stock",
  week: "The week",
};
const COLUMNS: [keyof Numbers, string][] = [["sent", "Sent"], ["arrived", "Arrived"], ["bounced", "Came back"], ["spam", "Spam"], ["failed", "Given up"], ["unknown", "Not known"]];
const of = ({ used, limit }: Mail["day"]) => (limit ? `${used} of ${limit}` : String(used));

/** How emails do. Only sums, and never whom they went to (013, FR-1221). */
export default async function MailPage() {
  const found = await askOperator<Mail>("/mail");
  if ("needs" in found) return <ProofPage />;
  const mail = found.data;
  return (
    <Overview here="Emails" title="Emails">
      {mail.service === "off" && <p className="notice"><strong>No emails go out.</strong> The server guide says how to connect Lettr.</p>}
      {mail.wrong_since && (
        <p className="notice">
          <strong>The email service refuses us since {day(mail.wrong_since)}.</strong> Look at your key and your domain there. All emails wait, for at most 3
          days.
        </p>
      )}
      {!mail.wrong_since && mail.waits_until && <p className="notice">The amount is used up. Emails go on at the next hour, day, or month.</p>}
      <ul className="numbers">
        <li><strong>{of(mail.day)}</strong> Today</li>
        <li><strong>{of(mail.month)}</strong> This month</li>
        <li><strong>{mail.waiting}</strong> Waiting</li>
      </ul>
      {mail.still_blocked.length > 0 && (
        <section className="card" aria-labelledby="blocked">
          <h2 id="blocked">Write to Lettr about these addresses</h2>
          <p>
            Their owners say that they work again, but Lettr still blocks them, and only its support can change that. Write to support@lettr.com: the
            address, “Hard bounce”, and that the mailbox works again.
          </p>
          <ul className="plain-list">
            {mail.still_blocked.map((one) => (
              <li key={one.account_id}><Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>{one.email}</Link></li>
            ))}
          </ul>
        </section>
      )}
      <section className="card" aria-labelledby="kinds">
        <h2 id="kinds">The last 30 days</h2>
        {!mail.reports && mail.service === "lettr" && <p className="hint">What arrived is not known yet, because Lettr does not report it. See the server guide.</p>}
        {mail.kinds.length === 0 ? (
          <p className="empty">Nothing was sent yet.</p>
        ) : (
          <div className="wide-table" tabIndex={0} role="region" aria-labelledby="kinds">
            <table className="bill">
              <thead><tr><th scope="col">Email</th>{COLUMNS.map(([key, name]) => <th key={key} scope="col">{name}</th>)}</tr></thead>
              <tbody>
                {mail.kinds.map((one) => (
                  <tr key={one.kind}>
                    <th scope="row">{NAMES[one.kind] ?? one.kind.replaceAll("_", " ")}</th>
                    {COLUMNS.map(([key]) => <td key={key}>{one[key]}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="card" aria-labelledby="news">
        <h2 id="news">Newsletters of stores</h2>
        {mail.newsletters === "off" ? (
          <p>They are locked for everybody. First a lawyer has to agree. Then the server guide says how to open them.</p>
        ) : (
          <>
            <p>Only stores that you allow can write to their readers. One with too many complaints stops by itself, and waits for you.</p>
            <ul className="plain-list">
              {mail.news_stores.map((one) => <li key={one.address}><strong>{one.address}</strong><span>{one.state === "allowed" ? "Allowed" : "Stopped"}</span></li>)}
            </ul>
            <OperatorForm
              path="/newsletters"
              fields={[
                { name: "address", label: "Address of the store" },
                { name: "decision", label: "Decision", options: [["allowed", "It may send newsletters"], ["stopped", "It may not"]] },
              ]}
              button="Decide"
            />
          </>
        )}
      </section>
    </Overview>
  );
}
