"use client";

import Link from "next/link";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type StoreChange } from "@/lib/api";
import { CHECKS } from "@/lib/texts";
import { StorePreview } from "../../preview/StorePreview";
import { Diff } from "./Diff";

const TITLES: Record<StoreChange["status"], string> = {
  generating: "Store Builder is still working on this",
  checking: "Store Builder is still working on this",
  ready: "What changes",
  accepted: "You accepted this change",
  discarded: "You discarded this change",
  failed: "This change did not work",
  refused: "This cannot be done here",
  no_change: "Nothing was changed",
  cancelled: "You cancelled this change",
};

export function ReviewWork({ path, first }: { path: string; first: StoreChange }) {
  const [change, setChange] = useState(first);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const open = change.status === "ready" && !change.outdated;

  async function decide(how: "accept" | "discard") {
    setBusy(true);
    setError(null);
    const target = `${path}/changes/${change.id}`;
    const decided = await callApi<StoreChange>("POST", `${target}/${how}`);
    if (decided.ok) setChange(decided.data);
    else {
      setError(decided.error);
      const latest = await callApi<StoreChange>("GET", target);
      if (latest.ok) setChange(latest.data);
    }
    setBusy(false);
  }

  return (
    <>
      <div className="head">
        <div>
          <h1>{change.request}</h1>
          {open && (
            <p className="hint">
              Accepting makes a new version of your store. Shoppers see it once you publish it.
            </p>
          )}
        </div>
        {open && (
          <div className="actions">
            <button type="button" className="quiet" disabled={busy} onClick={() => void decide("discard")}>
              Discard it
            </button>
            <button type="button" disabled={busy} onClick={() => void decide("accept")}>
              Accept this change
            </button>
          </div>
        )}
      </div>
      {error && <Notice error={error} />}
      <div className="review">
        <section className="card" aria-labelledby="state">
          <div role="status">
            <h2 id="state">{TITLES[change.status]}</h2>
          </div>
          {change.summary && <p>{change.summary}</p>}
          {change.notes.length > 0 && (
            <>
              <h3>What could not be done</h3>
              <ul>
                {change.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </>
          )}
          {change.checks.length > 0 && (
            <>
              <h3>Checks</h3>
              <ul className="tags" aria-label="Checks">
                {change.checks.map((check) => (
                  <li key={check.name} className={check.passed ? "tag good" : "tag warn"}>
                    {CHECKS[check.name] ?? check.name}: {check.passed ? "passed" : "failed"}
                  </li>
                ))}
              </ul>
              {change.checks.some((check) => !check.passed) && (
                <details>
                  <summary>Details for a developer</summary>
                  <ul>
                    {change.checks.flatMap((check) =>
                      check.problems.map((problem, index) => <li key={`${check.name}${index}`}>{problem}</li>),
                    )}
                  </ul>
                </details>
              )}
            </>
          )}
          {change.status === "accepted" && (
            <p>
              It is in your store now. <Link href={`${path}/preview`}>Look at your store</Link> or{" "}
              <Link href={`${path}/deploy`}>publish it</Link>.
            </p>
          )}
          {change.status === "discarded" && <p>Your store is exactly as it was.</p>}
          {change.status === "failed" && <p>Your store is exactly as it was. Try other words, or a smaller change.</p>}
          {change.outdated && (
            <p>
              Your store changed since this was made, so it can no longer be accepted.{" "}
              <Link href={`${path}/edit`}>Ask for it again</Link>.
            </p>
          )}
        </section>
        {change.diff && <Diff diff={change.diff} />}
      </div>
      {change.status === "ready" && (
        <section aria-labelledby="look">
          <h2 id="look">Your store with this change</h2>
          <StorePreview path={path} change={change.id} />
        </section>
      )}
    </>
  );
}
