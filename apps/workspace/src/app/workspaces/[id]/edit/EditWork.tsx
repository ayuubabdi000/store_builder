"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Job, type StoreChange } from "@/lib/api";
import { day } from "@/lib/texts";
import { useStoreWork } from "@/lib/useStoreWork";
import { Questions } from "../generate/Questions";
import { StorePreview } from "../preview/StorePreview";

type Props = {
  path: string;
  ownDesign: boolean;
  firstJob: Job | undefined;
  firstChanges: StoreChange[];
};

const KIND = "edit_store";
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
  const [seen, setSeen] = useState(false); // the store is opened only when somebody asks for it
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

  async function submit(event: FormEvent) {
    event.preventDefault();
    const wish = request.trim();
    setProblem(wish ? null : "Say what you want to change.");
    if (!wish) return document.getElementById("request")?.focus();
    if (!(await act("POST", "/jobs", { kind: KIND, request: wish }, price(KIND)))) setRequest("");
  }

  return (
    <>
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
        <form onSubmit={submit} noValidate>
          <label htmlFor="request">What do you want to change?</label>
          <div className="ideas" role="group" aria-label="Examples">
            {(ownDesign ? IDEAS : [OWN_DESIGN, ...IDEAS]).map((idea) => (
              <button key={idea} type="button" className="quiet" onClick={() => choose(idea)}>
                {idea}
              </button>
            ))}
          </div>
          <div className="idea">
            <textarea
              id="request"
              rows={3}
              maxLength={300}
              placeholder="Make the header darker, with a larger name…"
              value={request}
              aria-invalid={Boolean(problem)}
              aria-describedby={problem ? "request-problem request-hint" : "request-hint"}
              onChange={(event) => setRequest(event.target.value)}
            />
            <div className="idea-bar">
              <p className="hint" role="status">
                {isUnfinished(job)
                  ? "Store Builder is finishing other work on this store first."
                  : mine?.status === "cancelled"
                    ? "Cancelled. Your store stays as it was."
                    : "You see the result first. This can take several minutes."}
              </p>
              <button type="submit" disabled={busy || Boolean(isUnfinished(job))}>
                {busy ? "Sending…" : "Make this change"}
                <Price kind={KIND} />
              </button>
            </div>
          </div>
          {problem && (
            <p className="problem" id="request-problem">
              {problem}
            </p>
          )}
          <p className="hint" id="request-hint">
            Describe one change to the layout, spacing, shapes, or colors. Texts and prices are on the{" "}
            <Link href={`${path}/products`}>products page</Link>, and the name, main colors, and font on the{" "}
            <Link href={`${path}/brand`}>brand page</Link>.
          </p>
        </form>
      )}

      {seen ? (
        <StorePreview path={path} />
      ) : (
        <div className="actions">
          <button type="button" className="quiet" onClick={() => setSeen(true)}>Show my store here</button>
        </div>
      )}

      {changes.length > 0 && (
        <section aria-labelledby="history">
          <h2 id="history">Your changes</h2>
          <ul className="history">
            {changes.map((one) => (
              <li key={one.id}>
                <Link href={`${path}/changes/${one.id}`}>{one.request}</Link>
                <span className={one.status === "accepted" ? "tag good" : "tag"}>
                  {one.outdated ? "Out of date" : STATES[one.status]}
                </span>
                <time dateTime={one.created_at} suppressHydrationWarning>
                  {day(one.created_at)}
                </time>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
