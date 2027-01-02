"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { ChangeBox } from "@/components/ChangeBox";
import { Progress } from "@/components/Progress";
import type { Shown } from "@/components/ShopSketch";
import { useSide } from "@/components/StoreSide";
import { callApi, failureOf, isUnfinished, type ApiError, type Deployments, type Job, type StoreContact, type StoreState, type StoreVersion } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { Language } from "./Language";
import { Listed } from "./Listed";
import { Looks } from "./Looks";
import { PublishCard } from "./PublishCard";

type Props = { path: string; firstJob: Job | undefined; firstStore: StoreState; /** Only for owners who sell already. */ shown?: Shown | null };

/** For owners who sell already: made and renewed by fixed rules, without AI. */
const BY_RULES = "make_own_store";
const PUBLISH = "publish_store";
const OWN_ASKS = { brand: "Say who you are", products: "Add your products" };
const ASKS = { brand: "Approve your brand", products: "Approve your products" };

export function PreviewWork({ path, firstJob, firstStore, shown }: Props) {
  const router = useRouter();
  const own = firstStore.way === "own";
  const KIND = own ? BY_RULES : "build_store";
  const UPDATE = own ? BY_RULES : "update_store";
  const { job, content: store, error, busy, working, act } = useStoreWork(
    path,
    "/store",
    firstJob,
    firstStore,
  );
  const price = usePrice();
  useSide({ version: store.created ? (store.version ?? 0) : null });
  const pictures = store.pictures_on && !own ? store.pictures : 0;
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
      } else if (problem?.code === "no_plan") router.push("/account/plan"); // it leads back here
      else setRefused(problem);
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
  const looks = shown && <Looks path={path} shown={shown} look={store.look} busy={busy || Boolean(isUnfinished(job))} act={act} />;
  if (store.created)
    return (
      <>
        <div className="head">
          <h1>Your store</h1>
          <div className="actions">
            <Link className="pill light" href={`${path}/edit`}>
              Change the look{own && " with AI"}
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
        {!making && !store.own_design && looks}
        {!making && (store.changed || store.improved) && (
          <section className="card" aria-labelledby="newer">
            <h2 id="newer">Your store can be updated</h2>
            <p>
              {store.changed && `You changed your ${own ? "look, brand, products," : "brand, pictures,"} language, or whether shoppers can pay since version ${store.version} was made. `}
              {store.improved && `Upstoro has better pages now than when version ${store.version} was made. `}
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
        {!store.own_design && !own && (
          <p className="hint">
            Your store has the standard design, because making one of its own did not work this time. Choose
            “Change the look” to ask again.
          </p>
        )}
        {!making && store.pictures > 0 && !own && (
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
        {!making && <ChangeBox path={path} name={store.name} />}
      </>
    );
  const count = store.products === 1 ? "1 product" : `${store.products} products`;

  return (
    <>
      <h1>{own ? "Look and publish" : "Your store"}</h1>
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {making ? (
        progress
      ) : store.needs.length > 0 ? (
        <section className="card" aria-labelledby="locked">
          <h2 id="locked">{own ? "Two steps come first" : "Approve your brand and products first"}</h2>
          <p>Your store is made from {own ? "your own things" : "what you approved"}. This is still missing:</p>
          <ul className="plain">
            {store.needs.map((need) => (
              <li key={need}>
                <Link href={own ? `${path}/own/${need === "brand" ? "business" : need}` : `${path}/${need}`}>{(own ? OWN_ASKS : ASKS)[need]}</Link>
              </li>
            ))}
          </ul>
        </section>
      ) : own ? (
        <>
          {looks}
          <section className="card" aria-labelledby="ready">
            <h2 id="ready">Ready to make your store</h2>
            <p>
              We arrange {count} into a home page, categories, and a menu, then build and check everything. It needs no AI and no
              credits, and usually takes a few minutes. You see the real store before anybody else does.
            </p>
            <button type="button" disabled={busy || Boolean(isUnfinished(job)) || !store.look} onClick={() => act("POST", "/jobs", { kind: KIND })}>
              {failure ? "Try again" : "Make my store"}
            </button>
            <p className="hint" role="status">{!store.look ? "Choose a look first." : isUnfinished(job) ? "Upstoro is finishing other work on this store first." : "Nobody else can see it."}</p>
          </section>
        </>
      ) : (
        <section className="card" aria-labelledby="ready">
          <h2 id="ready">Ready to create your store</h2>
          <p>
            Upstoro arranges {count} into a home page, collections, and menus, gives it a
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
                ? "Upstoro is finishing other work on this store first."
                : "Nobody else can see it."}
          </p>
        </section>
      )}
    </>
  );
}
