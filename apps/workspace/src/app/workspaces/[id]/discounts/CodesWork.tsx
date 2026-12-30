"use client";

import { useRef, useState } from "react";
import { LossQuestion } from "@/components/LossQuestion";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Codes, type DiscountCode, type Loss } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";
import { date } from "@/lib/texts";
import { fromMoment, TimeFields, timeFrom } from "../TimeFields";

const STATES = {
  off: ["Switched off", "tag"],
  soon: ["Not yet", "tag"],
  over: ["Over", "tag"],
  up: ["Used up", "tag"],
  works: ["Works", "tag good"],
} as const;

function stateOf(code: DiscountCode, now: number): keyof typeof STATES {
  if (!code.on) return "off";
  if (now < Date.parse(code.begins)) return "soon";
  if (now >= Date.parse(code.ends)) return "over";
  if (code.most_uses !== null && code.used >= code.most_uses) return "up";
  return "works";
}

/** Codes such as "EID10": the list, a new one, and changing one. */
export function CodesWork({ path, first }: { path: string; first: Codes }) {
  const [codes, setCodes] = useState(first);
  const [open, setOpen] = useState<string | null>(null); // a code's ID, or "new"
  const [now] = useState(() => Date.now());

  const done = (saved: Codes) => {
    setCodes(saved);
    setOpen(null);
  };
  const takes = (code: DiscountCode) =>
    code.kind === "percent" ? `${code.value}%` : priced(code.value, codes.currency);

  return (
    <section className="card" aria-labelledby="codes">
      <h2 id="codes">Codes</h2>
      <p>
        A shopper types the code in the cart, or while ordering. One code counts for each order, never for the delivery, and also on products
        with a lowered price.
      </p>
      {open === "new" ? (
        <CodeForm path={path} currency={codes.currency} done={done} cancel={() => setOpen(null)} />
      ) : (
        <div className="actions">
          <button type="button" onClick={() => setOpen("new")}>New code</button>
        </div>
      )}
      {codes.codes.length > 0 && (
        <ul className="plain-list">
          {codes.codes.map((code) => {
            const [said, look] = STATES[stateOf(code, now)];
            return (
              <li key={code.id}>
                <strong>{code.word} <span className={look}>{said}</span></strong>
                <span>
                  {takes(code)} off
                  {code.smallest_minor > 0 && `, from ${priced(code.smallest_minor, codes.currency)}`}
                  {code.once_each && ", once for each phone number"}
                </span>
                <span className="hint" suppressHydrationWarning>
                  {date(code.begins)} to {date(code.ends)}. Used {code.used === 1 ? "once" : `${code.used} times`}
                  {code.most_uses !== null && ` of ${code.most_uses}`}.
                </span>
                {open === code.id ? (
                  <CodeForm path={path} currency={codes.currency} code={code} done={done} cancel={() => setOpen(null)} />
                ) : (
                  <span>
                    <button type="button" className="quiet" onClick={() => setOpen(code.id)}>
                      Change<span className="hidden-label"> {code.word}</span>
                    </button>
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

type FormProps = { path: string; currency: string; code?: DiscountCode; done: (saved: Codes) => void; cancel: () => void };

function CodeForm({ path, currency, code, done, cancel }: FormProps) {
  const [error, setError] = useState<ApiError | null>(null);
  const [losses, setLosses] = useState<Loss[] | null>(null);
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  async function save(agreed?: number) {
    if (!form.current) return;
    const data = new FormData(form.current);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const time = timeFrom(data);
    if (typeof time === "string") return setError(fromMoment(time));
    const smallest = text("smallest") ? minor(text("smallest")) : 0;
    if (Number.isNaN(smallest)) return setError(fromMoment("Write the smallest sum like 12.50, or leave it empty."));
    const body = {
      ...time,
      smallest_minor: smallest,
      most_uses: text("most") ? Number(text("most")) : null,
      once_each: data.get("once") === "on",
      on: code ? data.get("on") === "on" : true,
      ...(agreed !== undefined && { loss_agreed: agreed }),
      ...(code ? { revision: code.revision } : { word: text("word") }),
    };
    setBusy(true);
    const result = await callApi<Codes>(code ? "PUT" : "POST", `${path}/codes${code ? `/${code.id}` : ""}`, body);
    setBusy(false);
    if (result.ok) return done(result.data);
    setLosses(result.error.losses ?? null);
    if (result.error.losses) return setError(null);
    const wrong = result.error.fields;
    setError(wrong?.word ? fromMoment("Use 3 to 20 letters and digits for the code, without spaces.") : result.error);
  }

  const id = code?.id ?? "new";
  return (
    <form ref={form} className="confirm" onSubmit={(event) => { event.preventDefault(); void save(); }}>
      {error && <Notice error={error} />}
      {!code && (
        <>
          <label htmlFor="word">Code</label>
          <input id="word" name="word" required maxLength={20} autoComplete="off" autoCapitalize="characters" spellCheck={false} aria-describedby="word-hint" autoFocus />
          <p id="word-hint" className="hint">3 to 20 letters and digits, such as EID10. A word that is easy to guess is found easily.</p>
        </>
      )}
      <TimeFields id={id} currency={currency} first={code} />
      <label htmlFor={`${id}-smallest`}>Only from this sum on ({currency})</label>
      <input id={`${id}-smallest`} name="smallest" inputMode="decimal" defaultValue={code?.smallest_minor ? money(code.smallest_minor) : ""} aria-describedby={`${id}-smallest-hint`} />
      <p id={`${id}-smallest-hint`} className="hint">Empty means for every cart. The delivery does not count.</p>
      <label htmlFor={`${id}-most`}>How often it can be used</label>
      <input id={`${id}-most`} name="most" type="number" min={1} max={100000} defaultValue={code?.most_uses ?? ""} aria-describedby={`${id}-most-hint`} />
      <p id={`${id}-most-hint`} className="hint">Empty means without a limit. A canceled order gives its use back.</p>
      <label className="check"><input type="checkbox" name="once" defaultChecked={code?.once_each} /> Only once for each phone number</label>
      {code && <label className="check"><input type="checkbox" name="on" defaultChecked={code.on} /> This code is switched on</label>}
      {losses && <LossQuestion losses={losses} busy={busy} agree={save} back={() => setLosses(null)} />}
      <div className="actions">
        <button type="submit" disabled={busy}>{busy ? "Saving…" : code ? "Save" : "Add this code"}</button>
        <button type="button" className="quiet" onClick={cancel}>Cancel</button>
      </div>
    </form>
  );
}
