"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ExampleNote } from "@/components/ExampleNote";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Brand, type Job } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { BrandForm } from "./BrandForm";
import { DownloadBrand } from "./DownloadBrand";

type Props = {
  path: string;
  planConfirmed: boolean;
  firstJob: Job | undefined;
  firstBrand: Brand | null;
};

export function BrandWork({ path, planConfirmed, firstJob, firstBrand }: Props) {
  const { job, content: brand, error, busy, working, act } = useStoreWork(
    path,
    "/brand",
    firstJob,
    firstBrand,
  );
  const price = usePrice();
  const [changed, setChanged] = useState(false);
  const [request, setRequest] = useState("");
  const unfinished = Boolean(isUnfinished(job));
  const failure = failureOf(job, ["create_store", "create_brand"]);
  const planNeedsOwner = unfinished && !working;

  async function suggest(event?: FormEvent) {
    event?.preventDefault();
    const failed = await act("POST", "/jobs", { kind: "create_brand", request: request.trim() }, price("create_brand"));
    if (!failed) setRequest("");
  }

  return (
    <>
      {(brand?.is_example || job?.is_example) && <ExampleNote />}
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}

      {working && (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">
            {working.kind === "create_brand"
              ? "Working on your brand"
              : working.kind === "create_store"
                ? "Working on your brand and products"
                : "Working on your products"}
          </h2>
          <Progress job={working} />
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => act("POST", `/jobs/${working.id}/cancel`)}
          >
            Cancel this work
          </button>
        </section>
      )}
      {planNeedsOwner && (
        <p className="card">
          <span>
            Your <Link href={`${path}/generate`}>business plan</Link> needs you first. Your brand can
            be changed after that.
          </span>
        </p>
      )}

      {brand && !working && !planNeedsOwner && (
        <BrandForm
          key={brand.revision}
          brand={brand}
          productsPage={`${path}/products`}
          busy={busy}
          onChange={setChanged}
          save={(body) => act("PUT", "/brand", body)}
          approve={() => act("POST", "/brand/approve", { revision: brand.revision })}
        />
      )}

      {brand && !working && !changed && <DownloadBrand path={path} />}

      {!unfinished &&
        (!planConfirmed ? (
          <p>
            <Link href={`${path}/generate`}>Confirm your business plan</Link>
            {brand ? " to get another suggestion." : " first."}
          </p>
        ) : !brand ? (
          <div className="finish">
            <button type="button" disabled={busy} onClick={() => suggest()}>
              {failure ? "Try again" : "Create my brand"}
              <Price kind="create_brand" />
            </button>
            <p className="hint" role="status">
              {job?.status === "cancelled" && "Cancelled. Your plan is safe."}
            </p>
          </div>
        ) : (
          !changed && (
            <form className="card" onSubmit={suggest}>
              <div className="field">
                <label htmlFor="request">Suggest a new brand</label>
                <p id="request-hint" className="hint">
                  Say what should be different, or leave this empty for a fresh idea.
                  {(brand.approved || brand.earlier_approved) &&
                    " Your approved brand stays until you approve another."}
                </p>
                <textarea
                  id="request"
                  rows={2}
                  maxLength={500}
                  placeholder="More playful, with green…"
                  aria-describedby="request-hint"
                  value={request}
                  onChange={(event) => setRequest(event.target.value)}
                />
              </div>
              <button type="submit" className="quiet" disabled={busy}>
                Suggest a new brand
                <Price kind="create_brand" />
              </button>
            </form>
          )
        ))}
    </>
  );
}
