import type { Metadata } from "next";
import Link from "next/link";
import { askOperator } from "@/lib/operator";
import { day } from "@/lib/texts";
import { Overview, ProofPage } from "../Overview";
import { RuleForm, TryRules, type Rule } from "./RuleForms";

export const metadata: Metadata = { title: "Rules" };

/** What may not be sold, with the words that nobody else sees. */
export default async function OperatorRulesPage() {
  const found = await askOperator<(Rule & { changed_at: string })[]>("/rules");
  if ("needs" in found) return <ProofPage />;
  return (
    <Overview here="Rules" title="Rules">
      <p className="notice"><strong>Not yet checked by a lawyer.</strong> This first list is in force, and you can change all of it.</p>
      <p><Link href="/rules" prefetch={false}>What everybody can read</Link>. The words below are only for you.</p>
      <section className="card" aria-labelledby="try">
        <h2 id="try">Try the rules</h2>
        <TryRules />
      </section>
      {found.data.map((rule) => (
        <details key={rule.id} className="card">
          <summary>{rule.name.en}{!rule.on && " (not in force)"}</summary>
          <p className="hint">Changed on {day(rule.changed_at)}</p>
          <RuleForm key={rule.revision} rule={rule} />
        </details>
      ))}
      <section className="card" aria-labelledby="new-rule">
        <h2 id="new-rule">A new rule</h2>
        <RuleForm />
      </section>
    </Overview>
  );
}
