"use client";

import Link from "next/link";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Job, type StoreState } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { Language } from "./Language";
import { Listed } from "./Listed";
import { StorePreview } from "./StorePreview";

type Props = { path: string; firstJob: Job | undefined; firstStore: StoreState };

const KIND = "build_store";
const UPDATE = "update_store";
const ASKS = { brand: "Approve your brand", products: "Approve your products" };

export function PreviewWork({ path, firstJob, firstStore }: Props) {
  const { job, content: store, error, busy, working, act } = useStoreWork(
    path,
    "/store",
    firstJob,
    firstStore,
  );
  const price = usePrice();
  const making = working && [KIND, UPDATE].includes(working.kind) ? working : null;
  const failure = failureOf(job, [KIND, UPDATE]);
  const progress = making && (
    <section className="card" aria-labelledby="progress">
      <h2 id="progress">{store.created ? "Updating your store" : "Creating your store"}</h2>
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
  );
  if (store.created)
    return (
      <>
        <div className="head">
          <h1>Your store</h1>
          <div className="actions">
            <Link className="pill light" href={`${path}/edit`}>
              Change the look
            </Link>
            <Link className="pill" href={`${path}/deploy`}>
              Publish
            </Link>
          </div>
        </div>
        {error && <Notice error={error} />}
        {failure && <Notice error={failure} />}
        {progress}
        {!making && (store.changed || store.improved) && (
          <section className="card" aria-labelledby="newer">
            <h2 id="newer">Your store can be updated</h2>
            <p>
              {store.changed && `You changed your brand, pictures, or language since version ${store.version} was made. `}
              {store.improved && `Store Builder has better pages now than when version ${store.version} was made. `}
              An update makes a new version for you to look at. Shoppers see it once you publish it.
            </p>
            <button
              type="button"
              disabled={busy || Boolean(isUnfinished(job))}
              onClick={() => act("POST", "/jobs", { kind: UPDATE })}
            >
              Update my store
              <Price kind={UPDATE} />
            </button>
          </section>
        )}
        {!store.own_design && (
          <p className="hint">
            Your store has the standard design, because making one of its own did not work this time. Choose
            “Change the look” to ask again.
          </p>
        )}
        <Language store={store} busy={busy} act={act} />
        <Listed store={store} busy={busy} act={act} />
        <StorePreview key={store.version} path={path} />
      </>
    );
  const count = store.products === 1 ? "1 product" : `${store.products} products`;

  return (
    <>
      <h1>Your store</h1>
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {making ? (
        progress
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
            Store Builder arranges {count} into a home page, collections, and menus, gives it a
            design that fits {store.name}, then builds and checks everything. This can take several minutes.
          </p>
          <button
            type="button"
            disabled={busy || Boolean(isUnfinished(job))}
            onClick={() => act("POST", "/jobs", { kind: KIND }, price(KIND))}
          >
            {failure ? "Try again" : "Create my store"}
            <Price kind={KIND} />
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
