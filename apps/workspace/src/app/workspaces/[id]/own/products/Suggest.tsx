"use client";

import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { callApi, failureOf, type ApiError, type Job, type PhotoDrafts } from "@/lib/api";

const KIND = "suggest_from_photos";
const ASK_AGAIN = 1500;
const photos = (count: number) => (count === 1 ? "1 photo" : `${count} photos`);
const works = (job: Job | undefined) => job?.kind === KIND && (job.status === "queued" || job.status === "running");

type Props = {
  path: string;
  all: PhotoDrafts;
  firstJob: Job | undefined;
  busy: boolean;
  saveAll: () => Promise<boolean>;
  refresh: () => Promise<void>;
};

/** Names and texts from the photos, if the owner wants them and knows where the photos go (012, FR-1116). */
export function Suggest({ path, all, firstJob, busy, saveAll, refresh }: Props) {
  const [job, setJob] = useState(firstJob);
  const [starting, setStarting] = useState(false);
  const [left, setLeft] = useState(false); // "I type them myself", until the page is opened again
  const [error, setError] = useState<ApiError | null>(null);
  const asked = useRef(0); // for how many photos this began
  const price = usePrice();
  const count = all.to_look_at;
  const fives = Math.ceil(count / 5);
  const running = works(job);

  useEffect(() => {
    if (!running) return;
    let here = true;
    let timer: ReturnType<typeof setTimeout>;
    const look = async () => {
      const [jobs] = await Promise.all([callApi<Job[]>("GET", `${path}/jobs`), refresh()]);
      if (!here) return;
      if (jobs.ok) {
        setJob(jobs.data[0]);
        if (!works(jobs.data[0])) return void refresh(); // what came in the last moment
      }
      timer = setTimeout(look, ASK_AGAIN);
    };
    timer = setTimeout(look, ASK_AGAIN);
    return () => {
      here = false;
      clearTimeout(timer);
    };
  }, [running, path, refresh]);

  async function start() {
    setStarting(true);
    setError(null);
    const send = async (): Promise<ApiError | null> => {
      if (!(await saveAll())) return null; // the reason stands beside the field
      if (!all.photos_to_ai) {
        const said = await callApi("PUT", `${path}/own/photos-to-ai`, { wanted: true });
        if (!said.ok) return said.error;
      }
      // A name that was typed just now needs no suggestion any more. So it can be fewer than the button said, and never more.
      const now = await callApi<PhotoDrafts>("GET", `${path}/photo-drafts`);
      if (!now.ok) return now.error;
      const number = Math.min(count, now.data.to_look_at);
      if (number === 0) return null;
      asked.current = number;
      const begun = await callApi("POST", `${path}/photo-drafts/suggest`, { photos: number }, price(KIND, Math.ceil(number / 5)));
      if (!begun.ok) return begun.error;
      const jobs = await callApi<Job[]>("GET", `${path}/jobs`);
      if (jobs.ok) setJob(jobs.data[0]);
      return jobs.ok ? null : jobs.error;
    };
    setError(await send());
    await refresh();
    setStarting(false);
  }

  async function stop() {
    await callApi("PUT", `${path}/own/photos-to-ai`, { wanted: false });
    await refresh();
  }

  const failure = failureOf(job, [KIND]);
  if (running)
    return (
      <section className="card" aria-labelledby="suggest">
        <h2 id="suggest">The AI looks at your photos</h2>
        <p role="status">{asked.current > 0 ? `${Math.max(0, asked.current - count)} of ${photos(asked.current)} done.` : `${photos(count)} to go.`} You can type meanwhile. What you type always stays.</p>
        <button type="button" className="quiet" onClick={() => void callApi("POST", `${path}/jobs/${job!.id}/cancel`)}>Stop this</button>
      </section>
    );
  return (
    <>
      {error && <Notice error={error} />}
      {!error && failure && count > 0 && <Notice error={failure} />}
      {all.can_suggest && count > 0 && !left && (
        <section className="card" aria-labelledby="suggest">
          <h2 id="suggest">Let the AI suggest names?</h2>
          <p>It looks at each photo and suggests a name, a short text, and a category. You check them. It never suggests a price.</p>
          {!all.photos_to_ai && (
            <p>
              <strong>For this, your photos go to an outside AI service, Cloudflare.</strong> It says that it does not keep them and does not learn from
              them. Without this, you type the names yourself, and everything else works the same.
            </p>
          )}
          <div className="actions">
            <button type="button" disabled={busy || starting} onClick={start}>
              {starting ? "One moment…" : all.photos_to_ai ? `Suggest names for ${photos(count)}` : `Yes, look at ${photos(count)}`}
              <Price kind={KIND} count={fives} />
            </button>
            <button type="button" className="quiet" onClick={() => setLeft(true)}>I type them myself</button>
            {all.photos_to_ai && <button type="button" className="quiet" onClick={stop}>Do not show my photos to an AI</button>}
          </div>
        </section>
      )}
    </>
  );
}
