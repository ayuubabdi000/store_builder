"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ConfirmAddress } from "@/components/ConfirmAddress";
import { Notice } from "@/components/Notice";
import { Price, useCreditsOn } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { StoreLink } from "@/components/StoreLink";
import { failureOf, isUnfinished, type Account, type Deployments, type Job, type StoreContact, type StoreVersion } from "@/lib/api";
import { CHECKS, day } from "@/lib/texts";
import { useStoreWork } from "@/lib/useStoreWork";

type Props = {
  path: string;
  version: StoreVersion;
  firstJob: Job | undefined;
  firstDeployments: Deployments;
  account: Account;
  contact: StoreContact["contact"]; // what shoppers will see
  name: string;
};

const KIND = "publish_store";
const WAITING = 30_000; // milliseconds between looks, while the store waits for a place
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

export function DeployWork({ path, version, firstJob, firstDeployments, account, contact, name }: Props) {
  const router = useRouter();
  const { job, content, error, busy, working, act, refresh } = useStoreWork(
    path,
    "/deployments",
    firstJob,
    firstDeployments,
  );
  // It goes online by itself, so the page looks from time to time.
  const waits = content.waits;
  useEffect(() => {
    if (!waits) return;
    const timer = setInterval(() => document.visibilityState === "visible" && refresh(), WAITING);
    return () => clearInterval(timer);
  }, [waits, refresh]);
  const creditsOn = useCreditsOn(); // then a paid plan counts, and not a confirmed address
  const [asking, setAsking] = useState(false);
  const [closing, setClosing] = useState(false);
  const closed = content.closed_for.length > 0;
  const headline = useRef<HTMLHeadingElement>(null);

  /** The pressed button goes away, so the focus moves to the line that says what is true now. */
  async function move(target: "/offline" | "/online") {
    const problem = await act("POST", target);
    setClosing(false);
    if (!problem) headline.current?.focus();
  }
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
            {closed
              ? "Your store is still offline."
              : content.url
              ? "Your earlier version is still online."
              : "Your store is still private. Nobody else can see it."}
          </p>
        </>
      )}

      {content.url && (
        <section className="card" aria-labelledby="online">
          <h2 id="online" ref={headline} tabIndex={-1}>
            {closed ? "Your store is offline" : content.server_lost ? "Your store cannot be opened now" : content.is_example ? "Published as practice" : "Your store is online"}
          </h2>
          {!closed && !content.is_example ? (
            <>
              <p>{content.server_lost ? "Its link stays the same:" : `Version ${content.live_version} is open to everybody. This is its link:`}</p>
              <StoreLink url={content.url} name={name} />
            </>
          ) : (
            <p>
              Version {content.live_version} {closed ? "waits" : "is"} at{" "}
              <strong className="address">{content.url}</strong>
            </p>
          )}
          {closed ? (
            <>
              <p>Shoppers only see that it is closed. Everything is saved.</p>
              {content.closed_for.includes("contact") && (
                <p>It opens again as soon as you say below who is behind it.</p>
              )}
              {content.closed_for.includes("operator") ? (
                <p>
                  <strong>This store is blocked.</strong> The reason: {content.blocked ?? "not given"} If you do not agree, write to
                  the people who run Store Builder.
                </p>
              ) : content.closed_for.includes("unpaid") ? (
                <p>
                  <strong>Your plan has ended.</strong> With a plan, this store comes back by itself. <Link href="/account/plan">See your plan</Link>, or{" "}
                  <Link href={`${path}/orders`}>finish the open orders</Link>.
                </p>
              ) : (
                <div className="actions">
                  <button type="button" disabled={busy} onClick={() => move("/online")}>
                    Put it back online
                    <Price kind="publish_store" />
                  </button>
                  <Link className="pill light" href={`${path}/orders`}>See the orders</Link>
                </div>
              )}
            </>
          ) : content.is_example ? (
            <p className="hint">
              This copy of Store Builder only practices publishing. Nothing is on the internet, so this
              address does not open.
            </p>
          ) : (
            <div className="actions">
              <Link className="pill light" href={`${path}/orders`}>See the orders</Link>
            </div>
          )}
          {content.is_example && !closed && (
            <p>
              <Link href={`${path}/orders`}>See the orders</Link>
            </p>
          )}
          {!closed &&
            (closing ? (
              <div role="group" aria-labelledby="offline">
                <h3 id="offline">Take this store offline?</h3>
                <p>Shoppers can no longer open it or order. You can put it back at any time.</p>
                <div className="actions">
                  <button
                    type="button"
                    className="danger"
                    autoFocus
                    disabled={busy}
                    onClick={() => move("/offline")}
                  >
                    Yes, take it offline
                  </button>
                  <button type="button" className="quiet" onClick={() => setClosing(false)}>
                    Leave it online
                  </button>
                </div>
              </div>
            ) : (
              <div className="actions">
                <button type="button" className="quiet danger" onClick={() => setClosing(true)}>Take offline…</button>
              </div>
            ))}
        </section>
      )}

      {content.server_lost && !closed && (
        <section className="card" aria-labelledby="server-lost">
          <h2 id="server-lost">What has happened</h2>
          <p role="status">
            <strong>Its server does not answer.</strong> All places on our other servers are taken. Your store opens again by itself, as
            soon as its server is back or there is a place. Nothing is lost, and you do not have to do anything.
          </p>
        </section>
      )}

      {content.waits && !publishing && (
        <section className="card" aria-labelledby="waits">
          <h2 id="waits">Your store waits for a place</h2>
          <p role="status">
            <strong>It is not online yet.</strong> Every store needs a place on a server, and all of them are taken. As soon as there is one,
            we test your store and put it online. You do not have to do anything.
          </p>
          <div className="actions">
            <button type="button" className="quiet" disabled={busy} onClick={() => act("DELETE", "/deployments/waiting")}>Do not put it online by itself</button>
          </div>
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
        !isLive && !content.waits && (
          <section className="card" aria-labelledby="version">
            <h2 id="version">Version {version.number}</h2>
            <p>Made on {day(version.created_at)}.{closed && " Publishing it opens your store again."}</p>
            {!content.available ? (
              <p>
                Publishing is not connected yet. Your store is safe, and you can publish it here once a hosting
                service is connected.
              </p>
            ) : version.checks.length === 0 ? (
              <p>This version did not pass its checks, so it cannot be published.</p>
            ) : !account.confirmed && !creditsOn ? (
              <>
                <h3>Confirm your email address first</h3>
                <ConfirmAddress language="en" mail={account.mail} />
              </>
            ) : !contact ? (
              <p>Say first who is behind this store. You can do that just below.</p>
            ) : (
              <>
                <ul className="tags" aria-label="Checks it passed">
                  {version.checks.map((check) => (
                    <li key={check} className="tag good">
                      {CHECKS[check] ?? check}
                    </li>
                  ))}
                </ul>
                <p>
                  Shoppers will see who is behind this store: <strong>{contact.name}</strong>, {contact.email}
                  {contact.phone && `, ${contact.phone}`}. You can <a href="#contact">change it below</a>.
                </p>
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
                          const problem = await act("POST", `/versions/${version.id}/deploy`);
                          setAsking(false);
                          if (problem?.code === "no_plan") router.push("/account/plan"); // it leads back here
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
                    <Price kind="publish_store" />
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
                <span className={one.status === "live" && !closed ? "tag good" : "tag"}>
                  {one.status === "live" && closed ? "Offline" : STATES[one.status]}
                </span>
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
