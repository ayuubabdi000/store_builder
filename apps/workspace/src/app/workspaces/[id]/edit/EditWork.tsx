"use client";

import Link from "next/link";
import { useState } from "react";
import { Composer } from "@/components/Composer";
import { Notice } from "@/components/Notice";
import { usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { useSide } from "@/components/StoreSide";
import { failureOf, isUnfinished, type Job, type StoreChange } from "@/lib/api";
import { day } from "@/lib/texts";
import { useStoreWork } from "@/lib/useStoreWork";
import { Questions } from "../generate/Questions";

type Props = {
  path: string;
  ownDesign: boolean;
  firstJob: Job | undefined;
  firstChanges: StoreChange[];
};

const KIND = "edit_store";
const SHOWN = 4;
const OWN_DESIGN = "Give my store a look of its own that fits my brand";
const IDEAS = [
  "Make the buttons and pictures square",
  "Show two products next to each other on phones",
  "Use more space and larger headings on the home page",
];
const STATES: Record<StoreChange["status"], string> = {
  generating: "In progress",
  checking: "In progress",
  ready: "Ready to look at",
  accepted: "Accepted",
  discarded: "Discarded",
  failed: "Did not work",
  refused: "Not possible here",
  no_change: "Nothing changed",
  cancelled: "Cancelled",
};

export function EditWork({ path, ownDesign, firstJob, firstChanges }: Props) {
  const { job, content: changes, error, busy, working, act } = useStoreWork(
    path,
    "/changes",
    firstJob,
    firstChanges,
  );
  const [request, setRequest] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  useSide({ offered: true }); // the store is opened only when somebody asks for it
  const mine = job?.kind === KIND ? job : undefined;
  const failure = failureOf(job, [KIND]);
  const made = changes.find((one) => one.job_id === mine?.id);
  const asking = mine?.status === "waiting_for_approval" ? mine : null;
  const cancel = (id: string) => (
    <button
      type="button"
      className="quiet"
      disabled={busy}
      onClick={() => act("POST", `/jobs/${id}/cancel`)}
    >
      Cancel this work
    </button>
  );

  const price = usePrice();

  /** An example is only a start: it can be edited before it is sent. */
  function choose(idea: string) {
    setRequest(idea);
    document.getElementById("request")?.focus();
  }

  async function submit() {
    const wish = request.trim();
    setProblem(wish ? null : "Say what you want to change.");
    if (!wish) return document.getElementById("request")?.focus();
    if (!(await act("POST", "/jobs", { kind: KIND, request: wish }, price(KIND)))) setRequest("");
  }

  // As in a talk: the newest is at the bottom, where the next one is written.
  const talked = changes.slice(0, SHOWN).reverse();
  const earlier = changes.slice(SHOWN);
  const line = (one: StoreChange) => (
    <li key={one.id}>
      <p className="me"><Link href={`${path}/changes/${one.id}`}>{one.request}</Link></p>
      <p className="became">
        <span className={one.status === "accepted" ? "tag good" : "tag"}>
          {one.outdated ? "Out of date" : STATES[one.status]}
        </span>
        <time dateTime={one.created_at} suppressHydrationWarning>
          {day(one.created_at)}
        </time>
      </p>
    </li>
  );

  return (
    <>
      {changes.length > 0 && (
        <section aria-labelledby="history">
          <h2 id="history" className="hidden-label">Your changes</h2>
          {earlier.length > 0 && (
            <details className="ways">
              <summary>Earlier changes</summary>
              <ol className="changes">{earlier.map(line)}</ol>
            </details>
          )}
          <ol className="changes">{talked.map(line)}</ol>
        </section>
      )}
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {made?.status === "ready" && !made.outdated && (
        <section className="card" aria-labelledby="made">
          <h2 id="made">Your change is ready to look at</h2>
          <p>{made.summary}</p>
          <Link className="pill" href={`${path}/changes/${made.id}`}>
            Look at the change
          </Link>
          <p className="hint">Your store stays as it is until you accept.</p>
        </section>
      )}
      {(made?.status === "refused" || made?.status === "no_change") && (
        <section className="card" role="status" aria-labelledby="answer">
          <h2 id="answer">
            {made.status === "refused" ? "This cannot be done here" : "Nothing was changed"}
          </h2>
          <p>{made.summary}</p>
        </section>
      )}

      {asking ? (
        <>
          <Questions
            key={asking.id}
            questions={asking.questions}
            busy={busy}
            send={(answers) => void act("POST", `/jobs/${asking.id}/answers`, { answers })}
          />
          {cancel(asking.id)}
        </>
      ) : mine && working ? (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">Working on your change</h2>
          <Progress job={mine} />
          {cancel(mine.id)}
        </section>
      ) : (
        <Composer
          id="request"
          label="What do you want to change?"
          placeholder="Make the header darker, with a larger name…"
          hint={
            <>
              <span role="status">
                {isUnfinished(job)
                  ? "Upstoro is finishing other work on this store first."
                  : mine?.status === "cancelled"
                    ? "Cancelled. Your store stays as it was."
                    : "You see the result first. This can take several minutes."}
              </span>{" "}
              Texts and prices are on the <Link href={`${path}/products`}>products page</Link>, and the name, main colors, and font on
              the <Link href={`${path}/brand`}>brand page</Link>.
            </>
          }
          button="Make this change"
          kind={KIND}
          max={300}
          value={request}
          change={setRequest}
          send={() => void submit()}
          busy={busy}
          closed={Boolean(isUnfinished(job))}
          problem={problem}
        >
          {!request && (
            <div className="examples" role="group" aria-label="Examples">
              {(ownDesign ? IDEAS : [OWN_DESIGN, ...IDEAS]).map((idea) => (
                <button key={idea} type="button" className="quiet" onClick={() => choose(idea)}>
                  {idea}
                </button>
              ))}
            </div>
          )}
        </Composer>
      )}
    </>
  );
}
