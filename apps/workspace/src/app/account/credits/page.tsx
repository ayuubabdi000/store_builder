import type { Metadata } from "next";
import Link from "next/link";
import { Frame } from "@/components/Frame";
import type { Credits, WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { priced } from "@/lib/money";
import { load, requireUser } from "@/lib/session";
import { CheckoutCard } from "../plan/CheckoutCard";
import { BuyWork } from "./BuyWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.credits.title });

/** What is left, until when, and every change. */
export default async function CreditsPage({ searchParams }: { searchParams: Promise<{ before?: string | string[] }> }) {
  const user = await requireUser();
  const wanted = (await searchParams).before;
  const before = typeof wanted === "string" && /^[1-9]\d{0,8}$/.test(wanted) ? wanted : "";
  const [found, stores, { language, t }] = await Promise.all([
    load<Credits>(`/account/credits${before && `?before=${before}`}`),
    load<WorkspaceListItem[]>("/workspaces"),
    thisLanguage(),
  ]);
  const words = t.credits;
  const { month, others, next, changes } = found;
  const oldest = changes.at(-1)?.turn;
  const state = !found.on ? words.off : found.runs ? words.left : found.left > 0 ? words.waiting : words.none;
  return (
    <Frame user={user} stores={stores} language={language} title="Your credits">
      <main className="page products-page slim" lang={language}>
        <h1>{words.title}</h1>
        <section className="card" aria-label={words.title}>
          <p><strong>{fill(state, { left: String(found.left) })}</strong></p>
          <ul className="plain">
            {month && <li>{fill(words.month, { left: String(month.left), date: dayIn(language, month.until) })}</li>}
            {others.map((one) => (
              <li key={`${one.kind}${one.until}`}>
                {fill(one.kind === "bought" ? words.bought : words.given, { left: String(one.left), date: dayIn(language, one.until) })}
              </li>
            ))}
            {next && <li>{fill(words.next, { amount: String(next.amount), date: dayIn(language, next.begins) })}</li>}
          </ul>
          <p className="hint">{words.fair}</p>
          <p><Link href="/account/plan" prefetch={false}>{words.plans}</Link></p>
        </section>
        {found.checkout && (
          <CheckoutCard key={found.checkout.id} checkout={found.checkout} language={language} buys="credits" name={fill(words.pack, { credits: String(found.checkout.credits) })} />
        )}
        <BuyWork found={found} language={language} />
        {found.payments.length > 0 && (
          <section className="card" aria-labelledby="payments">
            <h2 id="payments">{t.plan.before}</h2>
            <ul className="plain-list">
              {found.payments.map((one) => (
                <li key={`${one.at}${one.reference}`}>
                  <strong>{fill(words.pack, { credits: String(one.credits) })}, {priced(one.price_minor, one.currency)}</strong>
                  <span>{dayIn(language, one.at)}, {one.reference}: {t.plan.states[one.state]}</span>
                  {one.why && <span className="address">{fill(t.plan.why, { why: one.why })}</span>}
                </li>
              ))}
            </ul>
          </section>
        )}
        {found.on && (
          <section className="card" aria-labelledby="prices">
            <h2 id="prices">{words.pricesTitle}</h2>
            {found.next_prices && <p className="notice">{fill(words.dearer, { date: dayIn(language, found.next_prices.begins) })}</p>}
            <table className="bill">
              <tbody>
                {Object.entries(words.work).map(([kind, name]) => (
                  <tr key={kind}>
                    <th scope="row">{kind === "create_missing_images" ? fill(words.each, { work: name }) : name}</th>
                    <td>
                      {found.prices[kind] ?? 0}
                      {found.next_prices?.credits[kind] !== undefined && <span className="hint"> {fill(words.soon, { price: String(found.next_prices.credits[kind]) })}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
        <section className="card" aria-labelledby="changes">
          <h2 id="changes">{words.listTitle}</h2>
          {changes.length === 0 && <p>{words.empty}</p>}
          <ul className="plain-list">
            {changes.map((one) => (
              <li key={one.turn}>
                <strong>
                  {one.amount > 0 ? `+${one.amount}` : `−${-one.amount}`} {words.what[one.what]}
                  {one.work && one.work in words.work && `: ${words.work[one.work as keyof typeof words.work]}`}
                </strong>
                <span>
                  {[
                    dayIn(language, one.at),
                    one.store && fill(words.inStore, { store: one.store }),
                    one.by === "helper" && words.byHelper,
                    one.state && words.states[one.state],
                    fill(words.after, { after: String(one.after) }),
                  ].filter(Boolean).join(", ")}
                </span>
                {one.why && <span className="address">{fill(words.reason, { why: one.why })}</span>}
              </li>
            ))}
          </ul>
          <p>
            {before && <Link href="/account/credits" prefetch={false}>{words.newest}</Link>}
            {before && found.more && " · "}
            {found.more && <Link href={`/account/credits?before=${oldest}`} prefetch={false}>{words.older}</Link>}
          </p>
        </section>
      </main>
    </Frame>
  );
}
