"use client";

import Link from "next/link";
import { useState } from "react";
import { AddPhotos } from "@/components/AddPhotos";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type ImagePlace, type Job, type StoreImages } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { PlaceEditor } from "./PlaceEditor";
import { Picture } from "./Picture";

type Props = { path: string; helps: boolean; firstJob: Job | undefined; firstImages: StoreImages; hasStore: boolean; /** The owner's own number of each product. */ numbers: Record<string, string | null> };

const KINDS = ["create_image", "create_missing_images", "change_image", "use_supplier_photo"];
const GROUPS = [
  { kind: "hero", title: "Main picture" },
  { kind: "banner", title: "Banners" },
  { kind: "brand", title: "Brand" },
  { kind: "product", title: "Products" },
] as const;
const keyOf = (place: ImagePlace) => place.product_id ?? place.kind;

export function ImagesWork({ path, helps, firstJob, firstImages, hasStore, numbers }: Props) {
  const { job, content, error, busy, working, act, refresh } = useStoreWork(
    path,
    "/images",
    firstJob,
    firstImages,
  );
  const [opened, setOpened] = useState<string | null>(null);
  const { available, ready } = content;
  // Helpers change pictures of products, and not the big ones of the store.
  // Without a brand, the AI makes none.
  const places = helps || !ready ? content.places.filter((one) => one.kind === "product") : content.places;
  const price = usePrice();
  const making = working && KINDS.includes(working.kind) ? working : null;
  const failure = failureOf(job, KINDS);
  const place = places.find((one) => keyOf(one) === opened);
  const missing = places.filter((one) => one.kind !== "brand" && !one.current && !one.draft);
  const products = places
    .filter((one) => one.kind === "product")
    .map((one) => ({ id: one.product_id!, name: one.label, number: numbers[one.product_id!] ?? null }));
  const own = { path, allowed: content.photos_allowed, helps, left: content.left, done: refresh };
  const drafts = places.filter((one) => one.draft).length;
  const isExample = places.some((one) => one.current?.is_example || one.draft?.is_example);

  return (
    <>
      {isExample && (
        <p className="example">
          <strong>Example only.</strong> No picture model is connected yet, so a stand-in draws
          simple shapes. They show how the page works.
        </p>
      )}
      {!available && (
        <p className="example">
          <strong>Pictures are not available right now.</strong> Your store can still go ahead with
          placeholders.
        </p>
      )}
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {making && (
        <section className="card" aria-label="Progress">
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
      )}
      {working && !making && (
        <p className="hint">Store Builder is busy with other work. New pictures can follow it.</p>
      )}

      {place ? (
        <PlaceEditor
          key={opened}
          path={path}
          place={place}
          busy={busy}
          canMake={available && ready && !isUnfinished(job)}
          ready={ready}
          own={own}
          canCopy={!isUnfinished(job)}
          act={act}
          close={() => setOpened(null)}
        />
      ) : (
        <>
          {products.length > 0 && (
            <section className="card" aria-labelledby="own-title">
              <h2 id="own-title">Your own photos</h2>
              <AddPhotos {...own} products={products} />
            </section>
          )}
          {!ready && !helps && (
            <p className="hint">
              The AI can make pictures too, once you have <Link href={`${path}/brand`}>your brand</Link>.
            </p>
          )}
          {(missing.length > 0 || drafts > 0) && !making && (
            <section className="card all-pictures" aria-label="All pictures">
              {drafts > 0 && (
                <p>
                  <strong>
                    {drafts === 1 ? "1 draft is" : `${drafts} drafts are`} waiting for you.
                  </strong>{" "}
                  AI pictures can be wrong. Check the color, the shape, and the number of pieces
                  before you keep one.
                </p>
              )}
              {missing.length > 0 && (
                <>
                  <p>
                    {missing.length === 1
                      ? "1 place still shows"
                      : `${missing.length} places still show`}{" "}
                    a placeholder.
                  </p>
                  {!helps && ready && (
                    <button
                      type="button"
                      disabled={busy || !available || Boolean(isUnfinished(job))}
                      onClick={() => act("POST", "/images/missing", undefined, price("create_missing_images", missing.length))}
                    >
                      Create all missing pictures
                      <Price kind="create_missing_images" count={missing.length} />
                    </button>
                  )}
                </>
              )}
            </section>
          )}
          {hasStore && !helps && (
            <p className="hint">
              A new main picture or banner reaches your store when you{" "}
              <Link href={`${path}/preview`}>update your store</Link>. Product pictures appear there
              as soon as you keep them.
            </p>
          )}
          <div className="places">
            {GROUPS.map(({ kind, title }) => {
              const group = places.filter((one) => one.kind === kind);
              return (
                <section key={kind} data-kind={kind} aria-labelledby={`group-${kind}`}>
                  <h2 id={`group-${kind}`}>{title}</h2>
                  {group.length === 0 && <p className="empty">You have no products yet.</p>}
                  <ul className="products">
                    {group.map((one) => (
                      <li key={keyOf(one)} className="product">
                        <Picture path={path} place={one} image={one.draft ?? one.current} />
                        <div className="tags">
                          {one.current && <span className="tag good">In use</span>}
                          {one.draft && <span className="tag warn">Draft</span>}
                          {!one.current && <span className="tag">Placeholder</span>}
                        </div>
                        {kind === "product" && <h3>{one.label}</h3>}
                        <div className="actions">
                          {one.draft && (
                            <>
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => act("POST", `/images/${one.draft?.id}/keep`)}
                              >
                                Keep<span className="hidden-label"> the draft of {one.label}</span>
                              </button>
                              <button
                                type="button"
                                className="quiet"
                                disabled={busy}
                                onClick={() => act("POST", `/images/${one.draft?.id}/discard`)}
                              >
                                Discard<span className="hidden-label"> the draft of {one.label}</span>
                              </button>
                            </>
                          )}
                          <button type="button" className="quiet" onClick={() => setOpened(keyOf(one))}>
                            Open<span className="hidden-label"> {one.label}</span>
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              );
            })}
          </div>
        </>
      )}
    </>
  );
}
