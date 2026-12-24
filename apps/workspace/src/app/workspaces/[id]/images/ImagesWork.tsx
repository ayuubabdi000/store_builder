"use client";

import { useState } from "react";
import { Notice } from "@/components/Notice";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type ImagePlace, type Job, type StoreImages } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { PlaceEditor } from "./PlaceEditor";
import { Picture } from "./Picture";

type Props = { path: string; firstJob: Job | undefined; firstImages: StoreImages };

const KINDS = ["create_image", "change_image", "use_supplier_photo"];
const GROUPS = [
  { kind: "brand", title: "Brand" },
  { kind: "product", title: "Products" },
  { kind: "hero", title: "Main picture" },
  { kind: "banner", title: "Banners" },
] as const;
const keyOf = (place: ImagePlace) => place.product_id ?? place.kind;

export function ImagesWork({ path, firstJob, firstImages }: Props) {
  const { job, content, error, busy, working, act } = useStoreWork(
    path,
    "/images",
    firstJob,
    firstImages,
  );
  const [opened, setOpened] = useState<string | null>(null);
  const { available, places } = content;
  const making = working && KINDS.includes(working.kind) ? working : null;
  const failure = failureOf(job, KINDS);
  const place = places.find((one) => keyOf(one) === opened);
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
          canMake={available && !isUnfinished(job)}
          canCopy={!isUnfinished(job)}
          act={act}
          close={() => setOpened(null)}
        />
      ) : (
        GROUPS.map(({ kind, title }) => {
          const group = places.filter((one) => one.kind === kind);
          return (
            <section key={kind} aria-labelledby={`group-${kind}`}>
              <h2 id={`group-${kind}`}>{title}</h2>
              {group.length === 0 && <p className="empty">You have no products yet.</p>}
              <ul className="products">
                {group.map((one) => (
                  <li key={keyOf(one)} className="product">
                    <Picture path={path} place={one} image={one.current ?? one.draft} />
                    <div className="tags">
                      {one.current && <span className="tag good">In use</span>}
                      {one.draft && <span className="tag warn">Draft</span>}
                      {!one.current && <span className="tag">Placeholder</span>}
                    </div>
                    {kind === "product" && <h3>{one.label}</h3>}
                    <div className="actions">
                      <button type="button" className="quiet" onClick={() => setOpened(keyOf(one))}>
                        Open<span className="hidden-label"> {one.label}</span>
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          );
        })
      )}
    </>
  );
}
