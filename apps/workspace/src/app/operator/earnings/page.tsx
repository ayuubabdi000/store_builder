import type { Metadata } from "next";
import Link from "next/link";
import { cost, dollars, priced } from "@/lib/money";
import { askOperator } from "@/lib/operator";
import { date } from "@/lib/texts";
import { WORKS } from "@/lib/works";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";
import { PricesForm, type Prices } from "./PricesForm";

export const metadata: Metadata = { title: "Earnings" };

type Provider = Record<"input" | "output" | "search" | "picture", number> & { begins: string };
type Kind = {
  kind: string;
  price: number;
  average: number | null;
  highest: number | null;
  /** What it costs, of what its credits bring in. */
  percent: number | null;
  dear: boolean;
} & Record<
  "count" | "failed" | "cost" | "failed_cost" | "without_cost" | "text" | "average_text" | "most_text" | "searches" | "pictures" | "credits" | "brings",
  number
>;
type SearchUse = Record<"now" | "before", { month: string; searches: number; looks: number }> & { looks_a_month: number };
type Earnings = {
  month: string;
  on: boolean; // whether owners pay credits now
  provider: Provider | null;
  kinds: Kind[];
  agents: { agent: string; answers: number; again: number; text: number; seconds: number }[];
  cost: number;
  brings: number;
  without_cost: number;
  money: { currency: string; minor: number }[];
  left: number;
};

const AGENTS: Record<string, string> = {
  business: "Plan",
  brand: "Brand",
  product: "Products",
  supervisor: "Review of products",
  store_builder: "Arranging the store",
  design: "Design",
  code: "Building the design",
};

const count = (value: number) => value.toLocaleString("en");

function beside(month: string, step: number) {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year!, number! - 1 + step, 1)).toISOString().slice(0, 7);
}

/** What AI work costs the operator, and what it brings in. */
export default async function EarningsPage({ searchParams }: { searchParams: Promise<{ month?: string | string[] }> }) {
  const wanted = (await searchParams).month;
  const month = typeof wanted === "string" && /^20\d\d-(0[1-9]|1[0-2])$/.test(wanted) ? wanted : "";
  const [found, prices, use] = await Promise.all([
    askOperator<Earnings>(`/earnings${month && `?month=${month}`}`),
    askOperator<Prices>("/prices"),
    askOperator<SearchUse>("/search-use"),
  ]);
  if ("needs" in found || "needs" in prices || "needs" in use) return <ProofPage />;
  const { provider, kinds, agents, money, ...all } = found.data;
  const name = new Date(`${all.month}-01T00:00:00Z`).toLocaleDateString("en", { month: "long", year: "numeric", timeZone: "UTC" });
  const failed = kinds.reduce((sum, one) => sum + one.failed_cost, 0);
  return (
    <Overview here="Earnings" title="Earnings">
      {!provider && <p className="notice"><strong>Your providers’ prices are missing.</strong> Type them below. The work is counted already, and gets its cost then.</p>}
      <section className="card" aria-labelledby="month">
        <h2 id="month">{name}</h2>
        <p>
          <Link href={`/operator/earnings?month=${beside(all.month, -1)}`} prefetch={false}>The month before</Link>{" · "}
          <Link href={`/operator/earnings?month=${beside(all.month, 1)}`} prefetch={false}>The month after</Link>
        </p>
        <ul className="numbers">
          <li><strong>{money.map((one) => priced(one.minor, one.currency)).join(" + ") || "$0"}</strong> Paid by owners</li>
          <li><strong>{cost(all.cost)}</strong> Cost of AI work</li>
          <li><strong>{cost(all.left)}</strong> Left, before the server and taxes</li>
          <li><strong>{cost(failed)}</strong> Of the cost: failed work</li>
        </ul>
        {money.some((one) => one.currency !== "USD") && <p className="hint">“Left” counts only what was paid in dollars.</p>}
        {provider && all.without_cost > 0 && <p className="hint">{count(all.without_cost)} without a cost, so the sum is too low.</p>}
      </section>

      <section className="card" aria-labelledby="kinds">
        <h2 id="kinds">Each kind of work</h2>
        {kinds.length === 0 && <p>No AI work in this month.</p>}
        {kinds.length > 0 && !all.on && <p>Credits are not switched on yet. The prices show what the work <em>would</em> bring in, at one cent for a credit.</p>}
        {kinds.some((one) => one.dear) && (
          <p className="notice"><strong>Too dear for its price:</strong> {kinds.filter((one) => one.dear).map((one) => `${WORKS[one.kind] ?? one.kind} (${one.percent} percent)`).join(", ")}. The cost of AI work should stay below 30 percent of what its credits bring in.</p>
        )}
        {kinds.map((one) => (
          <details key={one.kind}>
            <summary>
              {WORKS[one.kind] ?? one.kind}: {count(one.count)} {one.count === 1 ? "time" : "times"}
              {one.average !== null && `, ${cost(one.average)} on average`}
            </summary>
            <table className="bill">
              <tbody>
                <tr><th scope="row">Price</th><td>{one.price} {one.price === 1 ? "credit" : "credits"}</td></tr>
                <tr><th scope="row">Highest cost</th><td>{one.highest === null ? "Not known" : cost(one.highest)}</td></tr>
                <tr><th scope="row">All of them together</th><td>{cost(one.cost)}</td></tr>
                <tr><th scope="row">{all.on ? "Brings in" : "Would bring in"}<span className="hint">Without your own and failed work</span></th><td>{cost(one.brings)}</td></tr>
                <tr><th scope="row">Cost, of what it brings in<span className="hint">Without your own work. At most 30 percent is good.</span></th><td>{one.percent === null ? "Not known" : `${one.percent}%`}</td></tr>
                <tr><th scope="row">Failed</th><td>{count(one.failed)}</td></tr>
                <tr><th scope="row">Text on average<span className="hint">In tokens, the units of your AI provider</span></th><td>{count(one.average_text)}</td></tr>
                <tr><th scope="row">Most text</th><td>{count(one.most_text)}</td></tr>
                <tr><th scope="row">Searches</th><td>{count(one.searches)}</td></tr>
                <tr><th scope="row">Pictures</th><td>{count(one.pictures)}</td></tr>
              </tbody>
            </table>
          </details>
        ))}
        <p className="hint">Answers that never arrived are missing here, because nobody told us what they used. Compare with your provider’s bill.</p>
      </section>

      {agents.length > 0 && (
        <section className="card" aria-labelledby="agents">
          <h2 id="agents">Each AI agent</h2>
          <p>Which one uses the most text, in tokens. Pictures and searches are not in here.</p>
          {agents.map((one) => (
            <details key={one.agent}>
              <summary>{AGENTS[one.agent] ?? one.agent}: {count(one.text)} tokens</summary>
              <table className="bill">
                <tbody>
                  <tr><th scope="row">Answers</th><td>{count(one.answers)}</td></tr>
                  <tr><th scope="row">Text for one answer</th><td>{count(Math.round(one.text / one.answers))}</td></tr>
                  <tr><th scope="row">Time for one answer</th><td>{one.seconds} seconds</td></tr>
                  <tr><th scope="row">Asked again<span className="hint">Because the answer before was wrong. Few is good.</span></th><td>{count(one.again)}</td></tr>
                </tbody>
              </table>
            </details>
          ))}
        </section>
      )}

      <section className="card" aria-labelledby="prices">
        <h2 id="prices">Your prices, in credits</h2>
        <p>Cheaper prices count at once. Dearer ones begin after 7 days, and owners read about it until then. What somebody saw on a button always counts.</p>
        <details>
          <summary>Change your prices</summary>
          <PricesForm prices={prices.data} costs={Object.fromEntries(kinds.filter((one) => one.average !== null).map((one) => [one.kind, one.average!]))} />
        </details>
      </section>

      <section className="card" aria-labelledby="searching">
        <h2 id="searching">Searches and looks at suppliers</h2>
        <p>
          Once a week, the supplier’s price of each product in an online store is looked at again. Owners pay nothing for it, and each look costs you as much as
          one search.
        </p>
        <table className="bill">
          <tbody>
            <tr><th scope="row">Searches in this month</th><td>{count(use.data.now.searches)}</td></tr>
            <tr><th scope="row">Looks in this month</th><td>{count(use.data.now.looks)} of {count(use.data.looks_a_month)}</td></tr>
            <tr><th scope="row">Searches in the month before</th><td>{count(use.data.before.searches)}</td></tr>
            <tr><th scope="row">Looks in the month before</th><td>{count(use.data.before.looks)}</td></tr>
          </tbody>
        </table>
        {use.data.now.looks >= use.data.looks_a_month && <p className="notice"><strong>No more looks in this month.</strong> Searches of owners still work.</p>}
        <OperatorForm
          method="PUT"
          path="/search-use"
          fields={[{ name: "looks_a_month", label: "Most looks in one month", type: "number", least: 0, value: use.data.looks_a_month, hint: "20 products need about 87 a month. 0 switches the looks off." }]}
          button="Save this limit"
        />
      </section>

      <section className="card" aria-labelledby="provider">
        <h2 id="provider">What your providers charge</h2>
        <p>In dollars. New prices count from now, and work that already has a cost keeps it.{provider && ` These count since ${date(provider.begins)}.`}</p>
        <details open={!provider}>
          <summary>Change what they charge</summary>
          <OperatorForm
            method="PUT"
            path="/provider-costs"
            fields={[
              { name: "input", label: "A million tokens that the AI reads", type: "dollars", hint: "Like 0.15. Often called “input”.", value: provider ? dollars(provider.input) : undefined },
              { name: "output", label: "A million tokens that the AI writes", type: "dollars", hint: "Like 0.60. Often called “output”.", value: provider ? dollars(provider.output) : undefined },
              { name: "search", label: "One product search", type: "dollars", hint: "Like 0.001", value: provider ? dollars(provider.search) : undefined },
              { name: "picture", label: "One picture", type: "dollars", hint: "Like 0.0011. Type 0 if it is free.", value: provider ? dollars(provider.picture) : undefined },
            ]}
            button="Save these prices"
          />
        </details>
      </section>
    </Overview>
  );
}
