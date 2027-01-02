"use client";

import Link from "next/link";
import { useState } from "react";
import { MayUse } from "@/components/MayUse";
import { Notice } from "@/components/Notice";
import { small } from "@/components/Photo";
import { callApi, type ApiError, type PhotoDrafts } from "@/lib/api";
import { sendAll, type Chosen } from "@/lib/photos";

type Waiting = Chosen & { file: File; at: number };
const CLOSE = 50; // from here on, the page says how many more photos fit
const photos = (count: number) => (count === 1 ? "1 photo" : `${count} photos`);

/** Photos beside the idea. They become the products of the store, instead of found ones. */
export function IdeaPhotos({ path, first }: { path: string; first: PhotoDrafts }) {
  const [all, setAll] = useState(first);
  const [mine, setMine] = useState(first.photos_allowed);
  const [asked, setAsked] = useState(first.photos_allowed);
  const [sent, setSent] = useState<{ done: number; of: number } | null>(null);
  const [failed, setFailed] = useState<Waiting[]>([]);
  const [error, setError] = useState<ApiError | null>(null);
  const [over, setOver] = useState(0); // chosen, and too many without a plan
  const shown = all.drafts.flatMap((draft) => draft.photos.map((photo) => ({ photo, draft: draft.id })));
  const again = failed.filter((one) => !one.problem);

  async function refresh() {
    const fresh = await callApi<PhotoDrafts>("GET", `${path}/photo-drafts`);
    if (fresh.ok) setAll(fresh.data);
  }

  function choose(files: FileList | null) {
    const start = Math.max(0, ...all.drafts.map((one) => one.position)) + 1;
    const chosen = [...(files ?? [])].map((file, index) => {
      const id = crypto.randomUUID();
      return { id, target: id, name: file.name, file, at: start + index };
    });
    const fit = all.free ? chosen.slice(0, all.left) : chosen;
    setOver(chosen.length - fit.length);
    if (fit.length > 0) void send(fit);
  }

  async function send(chosen: Waiting[]) {
    setError(null);
    setFailed([]);
    setSent({ done: 0, of: chosen.length });
    const said = asked ? null : await callApi("POST", `${path}/own/photos-allowed`);
    if (said && !said.ok) {
      setSent(null);
      setFailed(chosen);
      return setError(said.error);
    }
    setAsked(true);
    const waiting = new Map(chosen.map((one) => [one.id, one]));
    let full = false;
    await sendAll(
      chosen,
      async ({ id }) => {
        if (full) return null; // the others would only be refused as well
        const one = waiting.get(id)!;
        const answer = await callApi("POST", `${path}/photo-drafts?id=${id}&at=${one.at}`, one.file);
        return answer.ok ? null : answer.error;
      },
      ({ id }, problem) => {
        if (!problem) {
          waiting.delete(id);
          if (!full) setSent((now) => now && { ...now, done: now.done + 1 });
        } else if (problem.code === "photos_need_plan") {
          full = true;
          waiting.delete(id);
          setError(problem);
        } else if (problem.code === "unreachable") setError(problem);
        else waiting.set(id, { ...waiting.get(id)!, problem });
      },
    );
    setFailed([...waiting.values()]);
    setSent(null);
    await refresh();
  }

  async function remove(draft: string) {
    const left = await callApi<PhotoDrafts>("DELETE", `${path}/photo-drafts/${draft}`);
    if (left.ok) setAll(left.data);
    setError(left.ok ? null : left.error);
  }

  return (
    <section className="card" aria-labelledby="idea-photos-title">
      <h2 id="idea-photos-title">Photos of your products, if you have some</h2>
      {!asked && <MayUse checked={mine} change={setMine} />}
      <div className="field">
        <label htmlFor="idea-photos">Choose photos from your phone or computer</label>
        <p id="idea-photos-hint" className="hint">
          These become the products of your store. Without photos, the AI looks for products.
          {all.free
            ? ` ${all.left === 0 ? "All places without a plan are taken" : `You can add ${photos(all.left)} now`}, and many more with a plan.`
            : all.left < CLOSE && ` There is room for ${photos(all.left)}.`}
          {!asked && !mine && " Confirm first that you may use them."}
        </p>
        <input
          id="idea-photos"
          type="file"
          multiple
          accept="image/jpeg,image/png,image/webp"
          disabled={!mine || sent !== null || all.left === 0}
          aria-describedby="idea-photos-hint"
          onChange={(event) => {
            choose(event.target.files);
            event.target.value = "";
          }}
        />
      </div>
      <p role="status" className="hint">{sent ? `${sent.done} of ${photos(sent.of)} saved…` : shown.length > 0 ? `${photos(shown.length)} saved.` : ""}</p>
      {over > 0 && !sent && (
        <p className="notice" role="alert">
          <strong>{photos(over)} did not fit.</strong> Without a plan, only the first ones are kept. <Link href="/account/plan" prefetch={false}>See the plans</Link>
        </p>
      )}
      {error && <Notice error={error} />}
      {failed.some((one) => one.problem) && (
        <ul className="plain">{failed.map((one) => one.problem && <li key={one.id} className="problem">{one.name}: {one.problem.message}</li>)}</ul>
      )}
      {again.length > 0 && !sent && <button type="button" className="quiet" onClick={() => send(again)}>Send the other {again.length} again</button>}
      {shown.length > 0 && (
        <ul className="idea-photos" aria-label="Your photos">
          {shown.map(({ photo, draft }, index) => (
            <li key={photo}>
              {/* Private, so Next.js cannot fetch it. */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img {...small(`/api/v1${path}/images/${photo}/file`)} sizes="6rem" loading="lazy" alt={`Photo ${index + 1}`} />
              <button type="button" className="quiet" disabled={sent !== null} onClick={() => remove(draft)}>
                Remove<span className="hidden-label"> photo {index + 1}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
