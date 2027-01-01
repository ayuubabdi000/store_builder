import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { PlanFacts } from "@/components/PlanFacts";
import { PowerKinds } from "@/components/PowerKinds";
import { TopBar } from "@/components/TopBar";
import { factsOf, powerOf } from "@/lib/facts";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill, workWithPrice } from "@/lib/language";
import { priced } from "@/lib/money";
import { findUser, openPrices } from "@/lib/session";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.prices.title });

/** Everything that somebody wants to know before paying. Without an account. */
export default async function PricesPage() {
  const [found, user, { language, languages, t }] = await Promise.all([openPrices(), findUser(), thisLanguage()]);
  if (!found) notFound();
  const { plans, pack, work, next_prices, example, begins } = found;
  const words = t.prices;
  const later = new Date(begins) > new Date();
  return (
    <>
      <TopBar user={user} prices={words.title} />
      <main className="page products-page slim" lang={language}>
        <div className="title-row">
          <h1>{words.title}</h1>
          <LanguageSwitch language={language} languages={languages} signedIn={user !== null} />
        </div>
        <p className="lead">{words.lead}</p>
        {later && <p className="notice">{fill(words.from, { date: dayIn(language, begins) })}</p>}

        <section className="card" aria-labelledby="plans">
          <h2 id="plans">{words.plans}</h2>
          <p><strong>{t.plan.power.rule}</strong></p>
          <ul className="plan-cards">
            {plans.map((one) => (
              <li key={`${one.name}${one.price_minor}${one.months}`} className="plan-card">
                <PlanFacts offer={one} facts={[...factsOf(t.plan.facts, one, one.credits, work.edit_store), powerOf(t.plan.power, one)]} words={t.plan} />
              </li>
            ))}
          </ul>
          <PowerKinds words={t.plan.power} />
          <p>{words.noTrial}</p>
          <p><Link className="pill" href={user ? "/account/plan" : "/register"}>{user ? t.plan.open : words.begin}</Link></p>
        </section>

        {example && (
          <section className="card" aria-labelledby="example">
            <h2 id="example">{words.exampleTitle}</h2>
            <p>{words.exampleIdea}</p>
            <blockquote lang="en">
              <p className="lines">{example.idea}</p>
            </blockquote>
            <p><a className="pill" href={example.url} target="_blank" rel="noreferrer">{fill(words.exampleOpen, { name: example.name })}</a></p>
            <p className="hint">{words.exampleHint}</p>
          </section>
        )}

        <section className="card" aria-labelledby="work">
          <h2 id="work">{t.credits.pricesTitle}</h2>
          {next_prices && <p className="notice">{fill(t.credits.dearer, { date: dayIn(language, next_prices.begins) })}</p>}
          <table className="bill">
            <tbody>
              {Object.entries(t.credits.work).map(([kind, name]) => (
                <tr key={kind}>
                  <th scope="row">{workWithPrice(t.credits, kind, name)}</th>
                  <td>
                    {work[kind] ?? 0}
                    {next_prices?.credits[kind] !== undefined && <span className="hint"> {fill(t.credits.soon, { price: String(next_prices.credits[kind]) })}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>{words.free}</p>
          <p className="hint">{t.credits.fair}</p>
        </section>

        {pack && (
          <section className="card" aria-labelledby="more">
            <h2 id="more">{t.credits.buyTitle}</h2>
            <p><strong>{fill(t.credits.buyWhat, { credits: String(pack.credits), price: priced(pack.price_minor, pack.currency) })}</strong> {t.credits.buyRules}</p>
          </section>
        )}
      </main>
    </>
  );
}
