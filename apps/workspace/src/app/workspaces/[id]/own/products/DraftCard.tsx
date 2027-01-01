"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { small } from "@/components/Photo";
import { callApi, type PhotoDraft, type PhotoDrafts } from "@/lib/api";
import { minor, money } from "@/lib/money";

const PAUSE = 800; // after the last letter
type Typed = { name: string; price: string; description: string; category: string; sizes: string; colors: string };
type Props = {
  path: string;
  draft: PhotoDraft;
  number: number;
  currency: string;
  busy: boolean;
  marked: boolean;
  mark: (on: boolean) => void;
  saved: (draft: PhotoDraft) => void;
  /** Ways to save what is typed in each card, for the page around them. */
  unsaved: Map<string, () => Promise<boolean>>;
  split: (photo: string) => void;
  remove: () => void;
};

const list = (text: string) => [...new Set(text.split(",").map((one) => one.trim()).filter(Boolean))];
const valuesOf = (draft: PhotoDraft, name: string) => draft.options.find((one) => one.name === name)?.values.join(", ") ?? "";
const asTyped = (draft: PhotoDraft): Typed => ({
  name: draft.name,
  price: draft.price_minor === null ? "" : money(draft.price_minor),
  description: draft.description,
  category: draft.category,
  sizes: valuesOf(draft, "Size"),
  colors: valuesOf(draft, "Color"),
});

/** One product that began as a photo. It saves itself a moment after somebody typed. */
export function DraftCard({ path, draft, number, currency, busy, marked, mark, saved, unsaved, split, remove }: Props) {
  const [typed, setTyped] = useState<Partial<Typed>>({});
  const [more, setMore] = useState(draft.options.length > 0);
  const [problem, setProblem] = useState("");
  const now = useRef({ draft, typed });
  now.current = { draft, typed };
  const running = useRef<Promise<boolean> | null>(null);
  const shown = { ...asTyped(draft), ...typed };
  const id = (name: string) => `${name}-${draft.id}`;
  const called = shown.name.trim() || `product ${number}`;
  const priceWrong = shown.price.trim() !== "" && !(minor(shown.price) > 0);

  const save = useCallback(async (): Promise<boolean> => {
    if (running.current) await running.current;
    const { draft: known, typed: said } = now.current;
    if (Object.keys(said).length === 0) return true;
    const whole = { ...asTyped(known), ...said };
    const amount = minor(whole.price);
    if (whole.price.trim() !== "" && !(amount > 0)) return false; // the reason stands below the price
    const work = (async () => {
      const options = [["Size", whole.sizes], ["Color", whole.colors]].map(([name, text]) => ({ name, values: list(text!) })).filter((one) => one.values.length > 0);
      const send = (draft: PhotoDraft, all: Typed) => callApi<PhotoDraft>("PATCH", `${path}/photo-drafts/${draft.id}`, {
        revision: draft.revision,
        name: all.name,
        description: all.description,
        category: all.category,
        price_minor: all.price.trim() ? amount : null,
        options,
      });
      let answer = await send(known, whole);
      if (!answer.ok && answer.error.code === "draft_changed") {
        // The AI may have written into other fields meanwhile. What somebody else has typed into the same one is never written over.
        const fresh = await callApi<PhotoDrafts>("GET", `${path}/photo-drafts`);
        const newer = fresh.ok ? fresh.data.drafts.find((one) => one.id === known.id) : undefined;
        const [before, after] = [asTyped(known), newer && asTyped(newer)];
        const mine = (Object.keys(said) as (keyof Typed)[]).every((key) => after?.[key] === before[key] || newer?.suggested.includes(key as "name"));
        if (newer && after && mine) answer = await send(newer, { ...after, ...said });
      }
      if (!answer.ok) {
        setProblem(answer.error.fields ? Object.values(answer.error.fields)[0]!.replace(/^Value error, /, "") : `${answer.error.message} ${answer.error.next_action}`);
        return false;
      }
      setProblem("");
      // What was typed meanwhile stays, and is saved next. The next save may begin before the page is drawn again.
      const left = Object.fromEntries(Object.entries(now.current.typed).filter(([key, value]) => said[key as keyof Typed] !== value));
      now.current = { draft: answer.data, typed: left };
      setTyped(left);
      saved(answer.data);
      return true;
    })();
    running.current = work;
    const done = await work;
    running.current = null;
    return done;
  }, [path, saved]);

  useEffect(() => {
    unsaved.set(draft.id, save);
    return () => void unsaved.delete(draft.id);
  }, [unsaved, draft.id, save]);
  useEffect(() => {
    if (Object.keys(typed).length === 0) return;
    const timer = setTimeout(() => void save(), PAUSE);
    return () => clearTimeout(timer);
  }, [typed, save]);

  const input = (name: keyof Typed, label: string, max: number, extra = {}) => (
    <div className="field">
      <label htmlFor={id(name)}>{label}<span className="hidden-label"> of {called}</span></label>
      <input id={id(name)} autoComplete="off" maxLength={max} value={shown[name]} onChange={(event) => setTyped({ ...typed, [name]: event.target.value })} onBlur={() => void save()} {...extra} />
    </div>
  );

  return (
    <li className="card photo-draft" data-open={draft.missing.length > 0 || undefined}>
      <ul className="draft-photos" aria-label={`Photos of ${called}`}>
        {draft.photos.map((photo, index) => (
          <li key={photo}>
            {/* Private, so Next.js cannot fetch it. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img {...small(`/api/v1${path}/images/${photo}/file`)} sizes={index ? "4rem" : "12rem"} loading="lazy" alt={`Photo ${index + 1} of ${called}`} />
            {draft.photos.length > 1 && (
              <button type="button" className="quiet" disabled={busy} onClick={() => split(photo)}>
                Apart<span className="hidden-label">: make photo {index + 1} of {called} a product of its own</span>
              </button>
            )}
          </li>
        ))}
      </ul>
      <div className="draft-words">
        <div className="pair">
          {input("name", "Name", 120)}
          {input("price", `Price (${currency})`, 9, { inputMode: "decimal", "aria-invalid": priceWrong, "aria-describedby": priceWrong ? id("wrong") : undefined })}
        </div>
        {priceWrong && <p id={id("wrong")} className="problem">Enter a price, like 12.50.</p>}
        <div className="field">
          <label htmlFor={id("text")}>Description, if you like<span className="hidden-label"> of {called}</span></label>
          <textarea id={id("text")} rows={2} maxLength={2000} value={shown.description} onChange={(event) => setTyped({ ...typed, description: event.target.value })} onBlur={() => void save()} />
        </div>
        {more ? (
          <div className="pair">
            {input("sizes", "Sizes, with commas", 300, { placeholder: "S, M, L" })}
            {input("colors", "Colors, with commas", 300, { placeholder: "Red, blue" })}
          </div>
        ) : (
          <button type="button" className="quiet" onClick={() => setMore(true)}>It has sizes or colors<span className="hidden-label">: {called}</span></button>
        )}
        {draft.suggested.length > 0 && <p className="hint">Suggested by the AI. Please check it.</p>}
        {!shown.name && draft.looked === "unclear" && <p className="hint">The AI could not see clearly what this is.</p>}
        {!shown.name && draft.looked === "failed" && <p className="hint">The AI had no suggestion for this photo.</p>}
        {problem && <p className="problem" role="alert">{problem}</p>}
        <div className="actions">
          <label className="check">
            <input type="checkbox" checked={marked} onChange={(event) => mark(event.target.checked)} />
            <span>Mark<span className="hidden-label"> {called}</span></span>
          </label>
          <button type="button" className="quiet" disabled={busy} onClick={remove}>Remove<span className="hidden-label"> {called}</span></button>
        </div>
      </div>
    </li>
  );
}
