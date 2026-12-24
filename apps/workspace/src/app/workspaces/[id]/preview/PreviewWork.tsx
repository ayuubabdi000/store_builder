"use client";

import Link from "next/link";
import { Notice } from "@/components/Notice";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Job, type StoreState } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { StorePreview } from "./StorePreview";

type Props = { path: string; firstJob: Job | undefined; firstStore: StoreState };

const KIND = "build_store";
const ASKS = { brand: "Approve your brand", products: "Approve your products" };

export function PreviewWork({ path, firstJob, firstStore }: Props) {
  const { job, content: store, error, busy, working, act } = useStoreWork(
    path,
    "/store",
    firstJob,
    firstStore,
  );
  if (store.created) return <StorePreview path={path} />;

  const making = working?.kind === KIND ? working : null;
  const failure = failureOf(job, [KIND]);
  const count = store.products === 1 ? "1 product" : `${store.products} products`;

  return (
    <>
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {making ? (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">Creating your store</h2>
          <Progress job={making} />
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => act("POST", `/jobs/${making.id}/cancel`)}
          >
            Cancel this work
          </button>
        </section>
      ) : store.needs.length > 0 ? (
        <section className="card" aria-labelledby="locked">
          <h2 id="locked">Approve your brand and products first</h2>
          <p>Your store is made from what you approved. This is still missing:</p>
          <ul className="plain">
            {store.needs.map((need) => (
              <li key={need}>
                <Link href={`${path}/${need}`}>{ASKS[need]}</Link>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <section className="card" aria-labelledby="ready">
          <h2 id="ready">Ready to create your store</h2>
          <p>
            Store Builder arranges {count} into a home page, collections, and menus with the look of{" "}
            {store.name}, then builds and checks everything.
          </p>
          <button
            type="button"
            disabled={busy || Boolean(isUnfinished(job))}
            onClick={() => act("POST", "/jobs", { kind: KIND })}
          >
            {failure ? "Try again" : "Create my store"}
          </button>
          <p className="hint" role="status">
            {job?.kind === KIND && job.status === "cancelled"
              ? "Cancelled. Nothing was lost."
              : isUnfinished(job)
                ? "Store Builder is finishing other work on this store first."
                : "Nobody else can see it."}
          </p>
        </section>
      )}
    </>
  );
}
