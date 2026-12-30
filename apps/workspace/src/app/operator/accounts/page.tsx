import type { Metadata } from "next";
import Link from "next/link";
import { askOperator, type OperatorAccount } from "@/lib/operator";
import { date } from "@/lib/texts";
import { Overview, ProofPage } from "../Overview";
import { FindAccount } from "./FindAccount";

export const metadata: Metadata = { title: "Accounts" };

export default async function AccountsPage({ searchParams }: { searchParams: Promise<{ page?: string }> }) {
  const page = Math.max(1, Number.parseInt((await searchParams).page ?? "1", 10) || 1);
  const found = await askOperator<{ total: number; accounts: OperatorAccount[] }>(`/accounts?page=${page}`);
  if ("needs" in found) return <ProofPage />;
  const { total, accounts } = found.data;
  return (
    <Overview here="Accounts" title="Accounts">
      <FindAccount />
      <p className="hint">{total === 1 ? "1 account" : `${total} accounts`}{total > accounts.length && `. These are ${accounts.length}.`}</p>
      <ul className="plain-list">
        {accounts.map((one) => (
          <li key={one.id}>
            <Link href={`/operator/accounts/${one.id}`} prefetch={false}>{one.email}</Link>
            <span>
              Since {date(one.created_at)}, {one.stores === 1 ? "1 store" : `${one.stores} stores`}, this month: {one.use.ai} AI work,{" "}
              {one.use.searches} searches, {one.use.pictures} pictures
            </span>
            <span>
              {!one.confirmed && <span className="tag warn">Not confirmed</span>}{" "}
              {one.blocked && <span className="tag warn">Blocked</span>}{" "}
              {one.delete_at && <span className="tag">Deleted on {date(one.delete_at)}</span>}
            </span>
          </li>
        ))}
      </ul>
      {total > page * 25 && <Link className="pill light" href={`/operator/accounts?page=${page + 1}`}>Older ones</Link>}
    </Overview>
  );
}
