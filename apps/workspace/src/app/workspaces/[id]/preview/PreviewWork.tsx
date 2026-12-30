"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { callApi, failureOf, isUnfinished, type ApiError, type Deployments, type Job, type StoreContact, type StoreState, type StoreVersion } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { Language } from "./Language";
import { Listed } from "./Listed";
import { PublishCard } from "./PublishCard";
import { StorePreview } from "./StorePreview";

type Props = { path: string; firstJob: Job | undefined; firstStore: StoreState };

const KIND = "build_store";
const UPDATE = "update_store";
const PUBLISH = "publish_store";
const ASKS = { brand: "Approve your brand", products: "Approve your products" };

export function PreviewWork({ path, firstJob, firstStore }: Props) {
  const { job, content: store, error, busy, working, act } = useStoreWork(
    path,
    "/store",
    firstJob,
    firstStore,
  );
  const price = usePrice();
  const pictures = store.pictures_on ? store.pictures : 0;
  const making = working && [KIND, UPDATE].includes(working.kind) ? working : null;
  const failure = failureOf(job, [KIND, UPDATE]);

  // Where shoppers find the store. Helpers cannot publish, so they get no answer, and no button.
  const [online, setOnline] = useState<Deployments | null>(null);
  const [contact, setContact] = useState<StoreContact["contact"]>(null);
  const [asking, setAsking] = useState(false);
  const [sure, setSure] = useState(false); // the question before a store is public for the first time
  const [refused, setRefused] = useState<ApiError | null>(null);
  const publishing = working?.kind === PUBLISH ? working : null;
  const isPublishing = publishing !== null;
  useEffect(() => {
    if (isPublishing) return; // again when it has ended
    let here = true;
    void callApi<Deployments>("GET", `${path}/deployments`).then((found) => here && found.ok && setOnline(found.data));
    void callApi<StoreContact>("GET", `${path}/contact`).then((found) => here && found.ok && setContact(found.data.contact ?? found.data.automatic));
    return () => {
      here = false;
    };
  }, [path, isPublishing, store.version]);

  /** Pressing "Publish" is the owner's yes to exactly the version that they see below. */
  async function publish() {
    setSure(false);
    setAsking(true);
    setRefused(null);
    const versions = await callApi<StoreVersion[]>("GET", `${path}/versions`);
    const shown = versions.ok ? versions.data.find((one) => one.number === store.version) : undefined;
    if (!versions.ok) setRefused(versions.error);
    else if (shown) {
      const problem = await act("POST", `/versions/${shown.id}/deploy`);
      if (problem?.code === "waiting_for_server") {
        const found = await callApi<Deployments>("GET", `${path}/deployments`);
        if (found.ok) setOnline(found.data);
      } else setRefused(problem);
    }
    setAsking(false);
  }
  const upToDate = online?.live_version === store.version && online?.closed_for.length === 0;
  const canPublish = online !== null && online.available && !online.delete_at && !online.waits && !upToDate;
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
            {canPublish && !sure && (
              <button type="button" disabled={busy || asking || Boolean(isUnfinished(job))} onClick={() => (online.url ? publish() : setSure(true))}>
                {publishing || asking ? "Publishing…" : "Publish"}
                <Price kind={PUBLISH} />
              </button>
            )}
          </div>
        </div>
        {canPublish && sure && (
          <section className="card" aria-labelledby="sure">
            <div role="group" aria-labelledby="sure">
              <h2 id="sure">Make this store public?</h2>
              <p>Anyone with the address will see your store, its products, and its prices. We test it first, and it only goes online if everything works.</p>
              <div className="actions">
                <button type="button" autoFocus disabled={busy || asking} onClick={publish}>
                  Yes, make it public
                  <Price kind={PUBLISH} />
                </button>
                <button type="button" className="quiet" onClick={() => setSure(false)}>Not yet</button>
              </div>
            </div>
          </section>
        )}
        {canPublish && !publishing && contact && (
          <p className="hint">
            “Publish” lets everybody open your store. Shoppers then also see who is behind it: <strong>{contact.name}</strong>, {contact.email}
            {contact.phone && `, ${contact.phone}`}. <Link href={`${path}/deploy#contact`}>Change that</Link>
          </p>
        )}
        {error && error.code !== refused?.code && <Notice error={error} />}
        {online && <PublishCard path={path} name={store.name} version={store.version} online={online} publishing={publishing} problem={refused ?? failureOf(job, [PUBLISH])} />}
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
        <StorePreview key={store.version} path={path} />
        {!store.own_design && (
          <p className="hint">
            Your store has the standard design, because making one of its own did not work this time. Choose
            “Change the look” to ask again.
          </p>
        )}
        {!making && store.pictures > 0 && (
          <p>
            <strong>{store.pictures === 1 ? "1 place still shows a placeholder." : `${store.pictures} places still show a placeholder.`}</strong>{" "}
            {store.pictures_on ? "You can make the pictures now. If that does not work, try again tomorrow." : "AI pictures are off now."}{" "}
            <Link href={`${path}/images`}>Open the pictures</Link>
          </p>
        )}
        {store.ai_pictures > 0 && (
          <p className="hint">
            AI made the pictures. They can be wrong, so look at each one before you publish.{" "}
            <Link href={`${path}/images`}>Change a picture</Link>
          </p>
        )}
        <Language store={store} busy={busy} act={act} />
        <Listed store={store} busy={busy} act={act} />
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
          {pictures > 0 ? (
            <p>
              AI also makes {pictures === 1 ? "1 picture" : `up to ${pictures} pictures`}: for your main page and products that have none.
              {price(KIND) !== undefined && " The price includes them. If one cannot be made, its credits come back."}
            </p>
          ) : (
            store.pictures > 0 && <p>AI pictures are off now, so {store.pictures === 1 ? "1 place begins" : `${store.pictures} places begin`} with a placeholder.</p>
          )}
          <button
            type="button"
            disabled={busy || Boolean(isUnfinished(job))}
            onClick={() => act("POST", "/jobs", { kind: KIND }, price(KIND, 1, pictures))}
          >
            {failure ? "Try again" : "Create my store"}
            <Price kind={KIND} pictures={pictures} />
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
