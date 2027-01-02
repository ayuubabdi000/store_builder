"use client";

import { useEffect, useRef, useState } from "react";
import { MayUse } from "@/components/MayUse";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { productFor, sendAll, type Chosen } from "@/lib/photos";

type Target = { id: string; name: string; number: string | null };
type Photo = Chosen & { file: File; url: string };
type Props = {
  path: string;
  /** One product, or all of them to choose from. */
  products: Target[];
  allowed: boolean;
  helps: boolean;
  /** How many more pictures the store can hold. */
  left: number;
  done: () => Promise<void>;
};

/** Sending these again would change nothing. */
const HOPELESS = ["photo_unusable", "photo_there_already"];
const KINDS = "image/jpeg,image/png,image/webp";
const photos = (count: number) => (count === 1 ? "1 photo" : `${count} photos`);

/** Own photos, as many as wanted. Each one is sent by itself, so one bad photo stops no other. */
export function AddPhotos({ path, products, allowed, helps, left, done }: Props) {
  const [chosen, setChosen] = useState<Photo[]>([]);
  const [mine, setMine] = useState(allowed);
  const [added, setAdded] = useState(0);
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<ApiError | null>(null);
  const urls = useRef(new Set<string>());
  useEffect(() => {
    const open = urls.current;
    return () => open.forEach((url) => URL.revokeObjectURL(url));
  }, []);
  const only = products.length === 1 ? products[0] : undefined;
  const ready = chosen.filter((one) => one.target && !HOPELESS.includes(one.problem?.code ?? ""));
  const open = chosen.filter((one) => !one.target).length;

  if (!allowed && helps) return <p className="hint">You can add photos here once the owner of the store has added the first one.</p>;

  function choose(files: FileList | null) {
    setProblem(null);
    setAdded(0);
    const more = [...(files ?? [])].map((file) => {
      const url = URL.createObjectURL(file);
      urls.current.add(url);
      return { id: crypto.randomUUID(), name: file.name, file, url, target: only?.id ?? productFor(file.name, products) };
    });
    setChosen((before) => [...before, ...more]);
  }

  const change = (id: string, target: string) => setChosen((all) => all.map((one) => (one.id === id ? { ...one, target } : one)));
  const leave = (id: string) => setChosen((all) => all.filter((one) => one.id !== id));

  async function send() {
    setSending(true);
    setProblem(null);
    setAdded(0);
    if (!allowed) {
      const said = await callApi("POST", `${path}/own/photos-allowed`);
      if (!said.ok) {
        setProblem(said.error);
        return setSending(false);
      }
    }
    setChosen((all) => all.map((one) => (ready.includes(one) ? { ...one, problem: undefined } : one)));
    const files = new Map(chosen.map((one) => [one.id, one.file]));
    await sendAll(
      ready,
      async (one) => {
        const sent = await callApi("POST", `${path}/products/${one.target}/photos?id=${one.id}`, files.get(one.id));
        return sent.ok ? null : sent.error;
      },
      (photo, wrong) => {
        if (!wrong) {
          setAdded((count) => count + 1);
          return leave(photo.id);
        }
        if (wrong.code === "unreachable") return setProblem(wrong);
        setChosen((all) => all.map((one) => (one.id === photo.id ? { ...one, problem: wrong } : one)));
      },
    );
    await done();
    setSending(false);
  }

  return (
    <div className="add-photos">
      {problem && <Notice error={problem} />}
      <div className="field">
        <label htmlFor="own-photos">{only ? "Add your own photos" : "Choose photos from your phone or computer"}</label>
        <p id="own-photos-hint" className="hint">
          JPEG, PNG, or WebP, at most 10 MB each. A real photo is shown before a made picture. Nothing is cut off.
          {left < 20 && ` Your store has room for ${photos(left)} more.`}
        </p>
        <input
          id="own-photos"
          type="file"
          multiple
          accept={KINDS}
          disabled={sending || left === 0}
          aria-describedby="own-photos-hint"
          onChange={(event) => {
            choose(event.target.files);
            event.target.value = ""; // so that the same photo can be chosen again
          }}
        />
      </div>

      {chosen.length > 0 && (
        <>
          <ul className="chosen-photos">
            {chosen.map((one) => (
              <li key={one.id}>
                {/* It is only on this device so far, so Next.js cannot fetch it. */}
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={one.url} alt={`Your photo ${one.name}`} />
                <div>
                  {only ? <p>{one.name}</p> : (
                    <label>
                      <span className="hidden-label">Product of {one.name}</span>
                      <select value={one.target} disabled={sending} onChange={(event) => change(one.id, event.target.value)}>
                        <option value="">Which product is this?</option>
                        {products.map((product) => <option key={product.id} value={product.id}>{product.name}</option>)}
                      </select>
                    </label>
                  )}
                  {one.problem && <p className="problem">{one.problem.message} {one.problem.next_action}</p>}
                </div>
                <button type="button" className="quiet" disabled={sending} onClick={() => leave(one.id)}>
                  Leave out<span className="hidden-label"> {one.name}</span>
                </button>
              </li>
            ))}
          </ul>
          {!allowed && <MayUse checked={mine} change={setMine} />}
          <div className="actions">
            <button type="button" disabled={sending || !mine || ready.length === 0} onClick={send}>
              {sending ? "One moment…" : ready.length > 0 ? `Add ${photos(ready.length)}` : "Add photos"}
            </button>
            {open > 0 && <span className="hint">{photos(open)} still {open === 1 ? "needs" : "need"} a product.</span>}
          </div>
        </>
      )}
      <p role="status" className={added > 0 && !sending ? "success" : "hint"}>
        {sending ? `${photos(added)} added so far.` : added > 0 && `${photos(added)} added.`}
      </p>
    </div>
  );
}
