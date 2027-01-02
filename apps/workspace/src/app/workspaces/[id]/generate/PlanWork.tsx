"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ExampleNote } from "@/components/ExampleNote";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { remember } from "@/lib/goOn";
import { failureOf, isUnfinished, type ApiError, type BusinessPlan, type Job } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { PlanForm } from "./PlanForm";
import { Questions } from "./Questions";

type Props = {
  path: string;
  submitted: boolean;
  firstJob: Job | undefined;
  firstPlan: BusinessPlan | null;
  photos: number; // that wait to become products
};

/** Shows where the work is, and whatever the owner has to do next. */
export function PlanWork({ path, submitted, firstJob, firstPlan, photos }: Props) {
  const router = useRouter();
  const { job, content: plan, error, busy, working, act } = useStoreWork(
    path,
    "/brief/summary",
    firstJob,
    firstPlan,
  );
  const price = usePrice();
  const brandPage = `${path}/brand`;

  /** Confirming starts the brand, so the owner goes there. */
  async function confirm(revision: number): Promise<ApiError | null> {
    const failed = await act("POST", "/brief/summary/confirm", { revision });
    if (!failed) router.push(brandPage);
    return failed;
  }

  async function start() {
    const failed = await act("POST", "/jobs", { kind: "create_store" }, price("create_store"));
    if (failed?.code !== "no_plan" || plan) return;
    remember(path.split("/").pop()!);
    router.push("/account/plan");
  }

  const waitingFor = isUnfinished(job) ? job.waiting_for : null;
  const showPlan = plan && !working && waitingFor !== "answer_questions";
  const failure = failureOf(job, ["create_store"]);
  const example = job?.is_example || plan?.is_example;

  const foot = (
    <div className={!plan && !isUnfinished(job) ? "card" : "finish"}>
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
          <Price kind="create_store" />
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
  );

  return (
    <>
      {example && <ExampleNote />}
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}

      {working && (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">{plan?.confirmed_at ? "Working on your store" : "Working on your plan"}</h2>
          <Progress job={working} />
          {plan?.confirmed_at && (
            <p>
              Your plan is confirmed. <Link href={brandPage}>Go to your brand</Link>.
            </p>
          )}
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
          photos={photos}
          busy={busy}
          canAskForChange={waitingFor === "confirm_business"}
          save={(body) => act("PUT", "/brief/summary", body)}
          brandPage={brandPage}
          confirm={() => confirm(plan.revision)}
          askForChange={(request) =>
            act("POST", "/brief/summary/change", { revision: plan.revision, request })
          }
        >
          {foot}
        </PlanForm>
      )}
      {!showPlan && foot}
    </>
  );
}
