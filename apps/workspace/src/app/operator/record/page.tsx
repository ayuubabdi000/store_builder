import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Record" };

type Log = { total: number; entries: { at: string; action: string; account_id: string | null; on_store: string | null; reason: string | null }[] };
type Leak = { id: string; found_at: string; what: string; notes: { at: string; text: string }[] };

export default async function RecordPage({ searchParams }: { searchParams: Promise<{ page?: string }> }) {
  const page = Math.max(1, Number.parseInt((await searchParams).page ?? "1", 10) || 1);
  const [log, leaks] = await Promise.all([askOperator<Log>(`/log?page=${page}`), askOperator<Leak[]>("/leaks")]);
  if ("needs" in log || "needs" in leaks) return <ProofPage />;
  return (
    <Overview here="Record" title="Record">
      <section className="card" aria-labelledby="done">
        <h2 id="done">What you did</h2>
        <p>Nobody can change or delete this here.</p>
        {log.data.entries.length === 0 && <p>Nothing yet.</p>}
        <ul className="plain-list">
          {log.data.entries.map((one) => (
            <li key={`${one.at}${one.action}`}>
              <strong>{one.action.replaceAll("_", " ")}</strong>
              {one.reason && <span>{one.reason}</span>}
              <span className="hint">
                {day(one.at)}
                {one.account_id && <> · <Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>account</Link></>}
              </span>
            </li>
          ))}
        </ul>
        {log.data.total > page * 25 && <Link className="pill light" href={`/operator/record?page=${page + 1}`}>Older ones</Link>}
      </section>
      <section className="card" aria-labelledby="leaks">
        <h2 id="leaks">Leaks of personal data</h2>
        <p>Follow docs/leak-plan.md. The Authority must know within 72 hours.</p>
        <ul className="plain-list">
          {leaks.data.map((one) => (
            <li key={one.id}>
              <strong>{day(one.found_at)}</strong>
              <span>{one.what}</span>
              {one.notes.map((note) => <span key={note.at} className="hint">{day(note.at)}: {note.text}</span>)}
              <OperatorForm path={`/leaks/${one.id}/notes`} fields={[{ name: "text", label: "What was done", type: "long" }]} button="Add" quiet />
            </li>
          ))}
        </ul>
        <OperatorForm path="/leaks" fields={[{ name: "what", label: "What happened?", type: "long", least: 3 }]} button="Record a leak" />
      </section>
    </Overview>
  );
}
