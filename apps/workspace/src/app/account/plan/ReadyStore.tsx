import Link from "next/link";
import type { Plan } from "@/lib/api";
import { fill, type Texts } from "@/lib/language";

type Props = { ready: NonNullable<Plan["ready"]>; runs: boolean; words: Texts["plan"]["ready"] };

/** A finished store that only needs a plan to go online, and then the way back to it. */
export function ReadyStore({ ready, runs, words }: Props) {
  return (
    <section className="card" aria-labelledby="ready">
      <h2 id="ready">{words.title}</h2>
      <p role="status">{fill(words.saved, { name: ready.name })} {runs ? words.now : words.choose}</p>
      {runs && (
        <div className="actions">
          <Link className="pill" href={`/workspaces/${ready.workspace_id}/${ready.own ? "own/look" : "preview"}`}>{words.go}</Link>
        </div>
      )}
    </section>
  );
}
