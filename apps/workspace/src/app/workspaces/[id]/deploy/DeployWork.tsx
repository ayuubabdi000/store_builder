"use client";

import Link from "next/link";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Deployments, type Job, type StoreVersion } from "@/lib/api";
import { CHECKS, day } from "@/lib/texts";
import { useStoreWork } from "@/lib/useStoreWork";

type Props = {
  path: string;
  version: StoreVersion;
  firstJob: Job | undefined;
  firstDeployments: Deployments;
};

const KIND = "publish_store";
const STATES: Record<Deployments["deployments"][number]["status"], string> = {
  queued: "Waiting to start",
  building: "Building",
  status_unknown: "Unknown, checking",
  verifying: "Testing",
  live: "Online now",
  replaced: "Replaced by a newer one",
  failed: "Did not go online",
  cancelled: "Cancelled",
};

export function DeployWork({ path, version, firstJob, firstDeployments }: Props) {
  const { job, content, error, busy, working, act } = useStoreWork(
    path,
    "/deployments",
    firstJob,
    firstDeployments,
  );
  const [asking, setAsking] = useState(false);
  const publishing = working?.kind === KIND ? working : null;
  const failure = failureOf(job, [KIND]);
  const isLive = content.live_version === version.number;
  const goingLive = publishing?.steps.some((step) => step.name === "go_live");

  return (
    <>
      {error && <Notice error={error} />}
      {failure && (
        <>
          <Notice error={failure} />
          <p>
            {content.url
              ? "Your earlier version is still online."
              : "Your store is still private. Nobody else can see it."}
          </p>
        </>
      )}

      {content.url && (
        <section className="card" aria-labelledby="online">
          <h2 id="online">{content.is_example ? "Published as practice" : "Your store is online"}</h2>
          <p>
            Version {content.live_version} is at <strong className="address">{content.url}</strong>
          </p>
          {content.is_example ? (
            <p className="hint">
              This copy of Store Builder only practices publishing. Nothing is on the internet, so this
              address does not open.
            </p>
          ) : (
            <div className="actions">
              <a className="pill" href={content.url} target="_blank" rel="noreferrer">
                Open my store
              </a>
              <Link className="pill light" href={`${path}/orders`}>See the test orders</Link>
            </div>
          )}
          {content.is_example && (
            <p>
              <Link href={`${path}/orders`}>See the test orders</Link>
            </p>
          )}
        </section>
      )}

      {publishing ? (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">Publishing version {version.number}</h2>
          <Progress job={publishing} />
          {content.deployments[0]?.status === "status_unknown" && (
            <p role="status">
              <strong>Unknown, checking.</strong> The hosting service is not answering. We ask again until we
              know, and we never publish twice.
            </p>
          )}
          {!goingLive && (
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={() => act("POST", `/jobs/${publishing.id}/cancel`)}
            >
              Cancel this work
            </button>
          )}
        </section>
      ) : (
        !isLive && (
          <section className="card" aria-labelledby="version">
            <h2 id="version">Version {version.number}</h2>
            <p>Made on {day(version.created_at)}.</p>
            {!content.available ? (
              <p>
                Publishing is not connected yet. Your store is safe, and you can publish it here once a hosting
                service is connected.
              </p>
            ) : version.checks.length === 0 ? (
              <p>This version did not pass its checks, so it cannot be published.</p>
            ) : (
              <>
                <ul className="tags" aria-label="Checks it passed">
                  {version.checks.map((check) => (
                    <li key={check} className="tag good">
                      {CHECKS[check] ?? check}
                    </li>
                  ))}
                </ul>
                {asking ? (
                  <div role="group" aria-labelledby="sure">
                    <h3 id="sure">Make this store public?</h3>
                    <p>
                      Anyone with the address will see your store, its products, and its prices. We test it
                      first, and it only goes online if everything works.
                    </p>
                    <div className="actions">
                      <button
                        type="button"
                        autoFocus
                        disabled={busy}
                        onClick={async () => {
                          await act("POST", `/versions/${version.id}/deploy`);
                          setAsking(false);
                        }}
                      >
                        Yes, make it public
                      </button>
                      <button type="button" className="quiet" onClick={() => setAsking(false)}>
                        Not yet
                      </button>
                    </div>
                  </div>
                ) : (
                  <button type="button" disabled={Boolean(isUnfinished(job))} onClick={() => setAsking(true)}>
                    {failure ? "Try again" : "Publish this version"}
                  </button>
                )}
                {isUnfinished(job) && (
                  <p className="hint">Store Builder is finishing other work on this store first.</p>
                )}
              </>
            )}
          </section>
        )
      )}

      {content.deployments.length > 0 && (
        <section aria-labelledby="history">
          <h2 id="history">History</h2>
          <ul className="history">
            {content.deployments.map((one) => (
              <li key={one.id}>
                <strong>Version {one.version}</strong>
                <span className={one.status === "live" ? "tag good" : "tag"}>{STATES[one.status]}</span>
                <time dateTime={one.created_at} suppressHydrationWarning>
                  {day(one.created_at)}
                </time>
                {one.problem && <span className="hint">{one.problem}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
