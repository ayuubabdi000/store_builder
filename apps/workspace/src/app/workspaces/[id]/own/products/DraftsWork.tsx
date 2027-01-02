"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import { MayUse } from "@/components/MayUse";
import { Notice } from "@/components/Notice";
import { ask } from "@/lib/ask";
import { callApi, type ApiError, type Catalog, type Job, type PhotoDraft, type PhotoDrafts } from "@/lib/api";
import { minor } from "@/lib/money";
import { sendAll, type Chosen } from "@/lib/photos";
import { DraftCard } from "./DraftCard";
import { Suggest } from "./Suggest";

type Waiting = Chosen & { file: File; at: number };

const AT_FIRST = 50; // cards on the page, so that hundreds of photos do not make it slow
const CLOSE = 50; // from here on, the page says how many more photos fit
const count = (n: number, what: string) => (n === 1 ? `1 ${what}` : `${n} ${what}s`);
const inOrder = (all: PhotoDraft[]) => [...all].sort((a, b) => a.position - b.position);

/** From many photos to products. Everything is saved while it is typed. */
export function DraftsWork({ path, first, firstJob, own }: { path: string; first: PhotoDrafts; firstJob: Job | undefined; /** Somebody who sells already, in four steps. Otherwise the store began with an idea. */ own: boolean }) {
  const router = useRouter();
  const [all, setAll] = useState(first);
  const [mine, setMine] = useState(first.photos_allowed);
  const [asked, setAsked] = useState(first.photos_allowed);
  const [failed, setFailed] = useState<Waiting[]>([]); // these can be sent again, or have a reason
  const [sent, setSent] = useState<{ done: number; of: number } | null>(null);
  const [marked, setMarked] = useState<string[]>([]);
  const [price, setPrice] = useState("");
  const [wrongPrice, setWrongPrice] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [cards, setCards] = useState(AT_FIRST);
  const unsaved = useRef(new Map<string, () => Promise<boolean>>());
  const { drafts } = all;
  const open = drafts.filter((one) => one.missing.length > 0).length;
  const again = failed.filter((one) => !one.problem);

  const keep = useCallback((draft: PhotoDraft) => {
    setAll((now) => ({ ...now, drafts: inOrder([...now.drafts.filter((one) => one.id !== draft.id), draft]) }));
  }, []);

  const refresh = useCallback(async () => {
    const fresh = await callApi<PhotoDrafts>("GET", `${path}/photo-drafts`);
    if (fresh.ok) setAll(fresh.data);
  }, [path]);

  /** Everything that somebody has just typed, so that nothing is lost by what follows. */
  const saveAll = async () => (await Promise.all([...unsaved.current.values()].map((save) => save()))).every(Boolean);

  async function run(work: () => Promise<{ ok: true; data: PhotoDrafts } | { ok: false; error: ApiError }>, done = "") {
    setBusy(true);
    setError(null);
    setNote("");
    if (await saveAll()) {
      const result = await work();
      if (result.ok) {
        setAll(result.data);
        setMarked([]);
        setNote(done);
      } else setError(result.error);
    }
    setBusy(false);
  }

  function choose(files: FileList | null) {
    const chosen = [...(files ?? [])];
    if (chosen.length === 0) return;
    const start = Math.max(0, ...drafts.map((one) => one.position)) + 1;
    void send(
      chosen.map((file, index) => {
        const id = crypto.randomUUID();
        return { id, target: id, name: file.name, file, at: start + index };
      }),
    );
  }

  async function send(photos: Waiting[]) {
    setError(null);
    setNote("");
    setFailed([]);
    setSent({ done: 0, of: photos.length });
    if (!asked) {
      const said = await callApi("POST", `${path}/own/photos-allowed`);
      if (!said.ok) {
        setSent(null);
        setFailed(photos);
        return setError(said.error);
      }
      setAsked(true);
    }
    const waiting = new Map(photos.map((one) => [one.id, one]));
    await sendAll(
      photos,
      async ({ id }) => {
        const one = waiting.get(id)!;
        const answer = await callApi<PhotoDraft>("POST", `${path}/photo-drafts?id=${id}&at=${one.at}`, one.file);
        if (answer.ok) keep(answer.data);
        return answer.ok ? null : answer.error;
      },
      ({ id }, problem) => {
        if (!problem) {
          waiting.delete(id);
          setSent((now) => now && { ...now, done: now.done + 1 });
        } else if (problem.code === "unreachable") setError(problem);
        else waiting.set(id, { ...waiting.get(id)!, problem });
      },
    );
    setFailed([...waiting.values()]);
    setSent(null);
    await refresh();
  }

  function priceForAll() {
    const amount = minor(price);
    setWrongPrice(!(amount > 0));
    if (amount > 0) void run(() => callApi<PhotoDrafts>("POST", `${path}/photo-drafts/price`, { price_minor: amount }), "The price is set where none was.");
  }

  async function finish() {
    setBusy(true);
    setError(null);
    if (!(await saveAll())) return setBusy(false);
    const made = await callApi<Catalog>("POST", `${path}/photo-drafts/finish`);
    if (!made.ok) {
      setBusy(false);
      return setError(made.error);
    }
    if (!made.data.approved) {
      const approved = await callApi<Catalog>("POST", `${path}/catalog/approve`, { version: made.data.version });
      // Something about them needs a closer look, which the page of all products has.
      if (!approved.ok) return router.push(`${path}/products`);
    }
    router.push(own ? `${path}/own/selling` : `${path}/products`);
  }

  return (
    <>
      <section className="card" aria-label="Photos">
        {!asked && <MayUse checked={mine} change={setMine} />}
        <div className="field">
          <label htmlFor="photos">Choose photos from your phone or computer</label>
          <p id="photos-hint" className="hint">
            JPEG, PNG, or WebP, as many as you like. Nothing is cut off.
            {all.left < CLOSE && ` Your store has room for ${count(all.left, "more photo")}.`}
            {all.room < 20 && all.over === 0 && ` There is room for ${count(all.room, "more product")}.`}
            {!mine && " Confirm first that you may use them."}
          </p>
          <input
            id="photos"
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp"
            disabled={!mine || sent !== null || all.left === 0}
            aria-describedby="photos-hint"
            onChange={(event) => {
              choose(event.target.files);
              event.target.value = "";
            }}
          />
        </div>
        <p role="status" className="hint">{sent ? `${sent.done} of ${count(sent.of, "photo")} saved…` : note}</p>
        {failed.some((one) => one.problem) && (
          <ul className="plain">
            {failed.map((one) => one.problem && <li key={one.id} className="problem">{one.name}: {one.problem.message}</li>)}
          </ul>
        )}
        {again.length > 0 && !sent && (
          <button type="button" onClick={() => send(again)}>Send the other {again.length} again</button>
        )}
      </section>
      {error && <Notice error={error} />}
      <Suggest path={path} all={all} firstJob={firstJob} busy={busy || sent !== null} saveAll={saveAll} refresh={refresh} />

      {drafts.length > 0 && (
        <>
          <div className="products-bar">
            <div>
              <h2>{count(drafts.length, "product")}</h2>
              <p className="hint">{open > 0 ? `${open} still ${open === 1 ? "needs" : "need"} a name or a price.` : "Everything is there."}</p>
              {all.over > 0 && <p className="notice">{count(all.over, "product")} too many: a store can have at most 100. Put photos of the same product together, or remove some.</p>}
            </div>
            <div className="one-price">
              <label htmlFor="one-price">One price for all ({all.currency})</label>
              <input id="one-price" inputMode="decimal" autoComplete="off" maxLength={9} value={price} aria-invalid={wrongPrice} aria-describedby={wrongPrice ? "one-price-problem" : undefined} onChange={(event) => setPrice(event.target.value)} />
              <button type="button" className="quiet" disabled={busy} onClick={priceForAll}>Use it where none is</button>
              {wrongPrice && <p id="one-price-problem" className="problem">Enter a price, like 12.50.</p>}
            </div>
          </div>
          {drafts.length > 1 && marked.length < 2 && (
            <p className="hint">Several photos of the same product? Mark them, and put them together.</p>
          )}
          <ul className="photo-drafts">
            {drafts.slice(0, cards).map((draft, index) => (
              <DraftCard
                key={draft.id}
                path={path}
                draft={draft}
                number={index + 1}
                currency={all.currency}
                busy={busy}
                marked={marked.includes(draft.id)}
                mark={(on) => setMarked((now) => (on ? [...now, draft.id] : now.filter((one) => one !== draft.id)))}
                saved={keep}
                unsaved={unsaved.current}
                split={(photo) => run(() => callApi<PhotoDrafts>("POST", `${path}/photo-drafts/${draft.id}/split`, { photo }), "The photo is a product of its own again.")}
                remove={async () => {
                  if (await ask(`Remove ${draft.name ? `“${draft.name}”` : `product ${index + 1}`} and its photos?`, "Yes, remove it", "No", true)) {
                    void run(() => callApi<PhotoDrafts>("DELETE", `${path}/photo-drafts/${draft.id}`), "Removed.");
                  }
                }}
              />
            ))}
          </ul>
          {drafts.length > cards && (
            <button type="button" className="quiet" onClick={() => setCards(cards + AT_FIRST)}>Show {Math.min(AT_FIRST, drafts.length - cards)} more of {drafts.length}</button>
          )}
          {marked.length > 1 && (
            <div className="card together" role="status">
              <button
                type="button"
                disabled={busy}
                onClick={() => run(() => callApi<PhotoDrafts>("POST", `${path}/photo-drafts/join`, { drafts: drafts.filter((one) => marked.includes(one.id)).map((one) => one.id) }), "They are one product now.")}
              >
                These {marked.length} are one product
              </button>
              <button type="button" className="quiet" onClick={() => setMarked([])}>Mark none</button>
            </div>
          )}
        </>
      )}

      <div className="finish">
        <Link className="pill light" href={own ? `${path}/own/business` : `${path}/products`}>Back</Link>
        <button type="button" disabled={busy || sent !== null || (drafts.length === 0 && all.products === 0)} onClick={finish}>
          {busy ? "One moment…" : own ? "Next: how you sell" : "These are my products"}
        </button>
        {drafts.length === 0 && all.products === 0 && <span className="hint">Add at least one product.</span>}
        {drafts.length === 0 && all.products > 0 && <span className="hint">You have {count(all.products, "product")} already.</span>}
      </div>
    </>
  );
}
