import type { Metadata } from "next";
import Link from "next/link";
import type { Receipts } from "@/lib/api";
import { priced } from "@/lib/money";
import { load, requireUser } from "@/lib/session";
import { DownloadMonth } from "./DownloadMonth";

export const metadata: Metadata = { title: "Receipts" };

const named = (month: string) =>
  new Date(`${month}-15T12:00:00Z`).toLocaleDateString("en", { month: "long", year: "numeric", timeZone: "UTC" });
const dayOf = (at: string) => new Date(at).toLocaleDateString("en", { dateStyle: "medium", timeZone: "UTC" });

type Props = { params: Promise<{ id: string }>; searchParams: Promise<{ month?: string | string[] }> };

export default async function ReceiptsPage({ params, searchParams }: Props) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const { month: asked } = await searchParams;
  const now = new Date().toISOString().slice(0, 7);
  const month = typeof asked === "string" && /^20\d\d-(0[1-9]|1[0-2])$/.test(asked) ? asked : now;
  const found = await load<Receipts>(`${path}/receipts?month=${month}`);
  const months = [...new Set([month, now, ...found.months])].sort().reverse();
  const money = (minor: number) => priced(minor, found.currency);
  return (
    <main className="page products-page slim">
      <h1>Receipts</h1>
      <p>
        Each paid real order gets one, and money that went back gets its own. They never change, and no number is missing. They have no name of
        a private shopper. The rate of your tax is under <Link href={`${path}/selling`}>Payment and delivery</Link>.
      </p>
      <nav aria-label="Months" className="tags">
        {months.map((one) => (
          <Link key={one} href={`${path}/receipts?month=${one}`} className="pill light" prefetch={false} aria-current={one === month ? "page" : undefined}>
            {named(one)}
          </Link>
        ))}
      </nav>
      <section className="card" aria-labelledby="month">
        <h2 id="month">{named(month)}</h2>
        {found.receipts.length === 0 ? (
          <p>There are no receipts in this month.</p>
        ) : (
          <>
            <p><strong>{money(found.total_minor)}</strong>{found.tax_minor > 0 && `, of this ${money(found.tax_minor)} tax`}. Money that went back is taken off.</p>
            <DownloadMonth path={path} month={month} />
            <ul className="plain-list">
              {found.receipts.map((one) => (
                <li key={one.number}>
                  <strong>
                    <a href={one.address} target="_blank" rel="noreferrer">{one.kind === "paid" ? "Receipt" : "Money back"} {one.number}</a>
                  </strong>
                  <span>
                    {one.kind === "back" && "−"}{money(one.total_minor)}, order {one.order_number}
                    {one.of !== null && `, belongs to receipt ${one.of}`}
                    {one.company && `, ${one.company}`}
                  </span>
                  <span className="hint">{dayOf(one.at)}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </main>
  );
}
