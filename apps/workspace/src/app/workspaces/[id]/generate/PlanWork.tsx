"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, isUnfinished, type ApiError, type BusinessPlan, type Job } from "@/lib/api";
import { PlanForm } from "./PlanForm";
import { Questions } from "./Questions";

const CHECK_EVERY = 1500;
const WORKER_IS_LATE = 15_000;

const stepNames: Record<string, string> = {
  business: "Reading your brief and planning the store",
};

type Props = {
  path: string;
  submitted: boolean;
  firstJob: Job | undefined;
  firstPlan: BusinessPlan | null;
};

/** Shows where the work is, and whatever the owner has to do next. */
export function PlanWork({ path, submitted, firstJob, firstPlan }: Props) {
  const [job, setJob] = useState(firstJob);
  const [plan, setPlan] = useState(firstPlan);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const [jobs, latest] = await Promise.all([
      callApi<Job[]>("GET", `${path}/jobs`),
      callApi<BusinessPlan | null>("GET", `${path}/brief/summary`),
    ]);
    if (!jobs.ok) return setError(jobs.error);
    if (!latest.ok) return setError(latest.error);
    setError(null);
    setPlan(latest.data);
    setJob(jobs.data[0]);
  }, [path]);

  const working = job?.status === "queued" || job?.status === "running";
  useEffect(() => {
    if (!working) return;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    // One check at a time, so that a slow connection never builds up a queue.
    const check = async () => {
      await refresh();
      if (!stopped) timer = setTimeout(check, CHECK_EVERY);
    };
    timer = setTimeout(check, CHECK_EVERY);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [working, refresh]);

  /** Sends one action, then shows the new state. Returns the problem, if any. */
  async function act(method: string, address: string, body?: unknown): Promise<ApiError | null> {
    setBusy(true);
    setError(null);
    const result = await callApi(method, `${path}${address}`, body);
    if (result.ok) await refresh();
    else if (!result.error.fields) setError(result.error);
    setBusy(false);
    return result.ok ? null : result.error;
  }

  const start = () => act("POST", "/jobs", { kind: "create_store" });
  const waitingFor = isUnfinished(job) ? job.waiting_for : null;
  const showPlan = plan && !working && waitingFor !== "answer_questions";
  const example = job?.is_example || plan?.is_example;

  return (
    <>
      {example && (
        <p className="example">
          <strong>Example only.</strong> No AI model is connected yet, so a stand-in writes these
          texts. They show how the page works and are not advice.
        </p>
      )}
      {error && <Notice error={error} />}
      {job?.status === "failed" && job.error && <Notice error={job.error} />}

      {working && (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">Working on your plan</h2>
          <Progress job={job} />
        </section>
      )}
      {waitingFor === "answer_questions" && job && (
        <Questions
          key={job.id}
          questions={job.questions}
          busy={busy}
          send={(answers) => act("POST", `/jobs/${job.id}/answers`, { answers })}
        />
      )}
      {showPlan && (
        <PlanForm
          key={plan.revision}
          plan={plan}
          busy={busy}
          canAskForChange={waitingFor === "confirm_business"}
          save={(body) => act("PUT", "/brief/summary", body)}
          confirm={() => act("POST", "/brief/summary/confirm", { revision: plan.revision })}
          askForChange={(request) =>
            act("POST", "/brief/summary/change", { revision: plan.revision, request })
          }
        />
      )}

      <div className="finish">
        {isUnfinished(job) ? (
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => act("POST", `/jobs/${job.id}/cancel`)}
          >
            Cancel this work
          </button>
        ) : submitted ? (
          <button type="button" className={plan ? "quiet" : ""} disabled={busy} onClick={start}>
            {plan ? "Make a new plan" : job ? "Try again" : "Create my business plan"}
          </button>
        ) : (
          <p>
            <Link href={`${path}/brief`}>Finish and submit your brief</Link> first.
          </p>
        )}
        <p className="hint" role="status">
          {job?.status === "cancelled" && "Cancelled. Nothing was lost."}
          {plan && !isUnfinished(job) && submitted && "A new plan replaces this one."}
        </p>
      </div>
    </>
  );
}

function Progress({ job }: { job: Job }) {
  const [late, setLate] = useState(false);
  const queued = job.status === "queued";
  useEffect(() => {
    setLate(false);
    if (!queued) return;
    const timer = setTimeout(() => setLate(true), WORKER_IS_LATE);
    return () => clearTimeout(timer);
  }, [queued]);

  return (
    <div role="status">
      <ul className="progress">
        {job.steps.length === 0 && <li data-status="running">Getting ready</li>}
        {job.steps.map((step) => (
          <li key={step.name} data-status={step.status}>
            {stepNames[step.name] ?? step.name}
          </li>
        ))}
      </ul>
      <p className="hint">
        {late
          ? "This is taking longer than usual. The background worker may not be running."
          : "You can close this page. The work continues."}
      </p>
    </div>
  );
}
