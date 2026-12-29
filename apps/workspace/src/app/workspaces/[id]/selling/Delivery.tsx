"use client";

import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Selling } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";

type Draft = { key: number; id: string | null; name: string; price: string; time: string };
type Wrong = Record<string, string>;

const MOST = 20;
const HOURS = [6, 12, 24, 48, 72, 168];
const hours = (count: number) => (count < 48 ? `${count} hours` : `${count / 24} days`);

/** Where the owner delivers, for how much, and what happens with returns. */
export function Delivery({ path, selling }: { path: string; selling: Selling }) {
  const router = useRouter();
  const next = useRef(0);
  const form = useRef<HTMLFormElement>(null);
  const [areas, setAreas] = useState<Draft[] | null>(null);
  const [collects, setCollects] = useState(selling.collect.on);
  const [wrong, setWrong] = useState<Wrong>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const { collect, currency, suggested } = selling;

  const draft = (one?: Selling["areas"][number]): Draft => ({
    key: next.current++, id: one?.id ?? null, name: one?.name ?? "", price: one ? money(one.price_minor) : "", time: one?.time ?? "",
  });
  const change = (key: number, fields: Partial<Draft>) => setAreas(areas!.map((one) => (one.key === key ? { ...one, ...fields } : one)));

  /** Somebody corrects it, so the message goes. */
  const right = (name: string) => wrong[name] && setWrong({ ...wrong, [name]: "" });

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const found: Wrong = {};
    // An area without a single letter is only an empty form, for example when shoppers collect everything.
    const written = areas!.filter((one) => `${one.name}${one.price}${one.time}`.trim());
    const names = written.map((one) => one.name.trim().toLowerCase());
    const sent = written.map((one, index) => {
      const price = minor(one.price);
      if (!names[index]) found[`${one.key}-name`] = "Write the name of the area.";
      else if (names.indexOf(names[index]!) !== index) found[`${one.key}-name`] = "This area is there already.";
      if (Number.isNaN(price)) found[`${one.key}-price`] = one.id === null && one.name === suggested.area
        ? "Write an amount, like 1.50, or remove this area."
        : "Write an amount, like 1.50. Write 0 if it is free.";
      return { id: one.id, name: one.name, price_minor: price, time: one.time };
    });
    if (collects && !text("place")) found.place = "Write where products are collected.";
    setWrong(found);
    const [first] = Object.keys(found);
    if (first) return form.current?.querySelector<HTMLElement>(`[id="area-${first}"]`)?.focus();
    setBusy(true);
    setError(null);
    const result = await callApi("PUT", `${path}/selling`, {
      areas: sent,
      collect: { on: collects, place: collects ? text("place") : collect.place, time: collects ? text("when") : collect.time },
      returns: text("returns"),
      return_days: Number(text("days")),
      pay_hours: Number(text("hours")),
      revision: selling.revision,
    });
    setBusy(false);
    if (!result.ok) return setError(result.error);
    setAreas(null);
    router.refresh();
  }

  const field = (one: Draft, name: "name" | "price" | "time", label: string, hint: string, most: number) => {
    const id = `area-${one.key}-${name}`;
    const problem = wrong[`${one.key}-${name}`];
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <input id={id} type="text" inputMode={name === "price" ? "decimal" : undefined} value={one[name]} maxLength={most} autoComplete="off"
          aria-invalid={Boolean(problem)} aria-describedby={`${id}-hint`} onChange={(event) => (change(one.key, { [name]: event.target.value }), right(`${one.key}-${name}`))} />
        <p id={`${id}-hint`} className={problem ? "problem" : "hint"}>{problem || hint}</p>
      </div>
    );
  };

  if (!areas)
    return (
      <section className="card" aria-labelledby="delivery">
        <h2 id="delivery">Delivery and returns</h2>
        {selling.areas.length === 0 && !collect.on && <p>Nothing yet. Say where you deliver, and for how much.</p>}
        {(selling.areas.length > 0 || collect.on || selling.returns) && <ul className="plain-list">
          {selling.areas.map((one) => (
            <li key={one.id}>
              <strong>{one.name}</strong>
              <span>{one.price_minor === 0 ? "Free" : priced(one.price_minor, currency)}{one.time && `, ${one.time}`}</span>
            </li>
          ))}
          {collect.on && <li><strong>Collecting</strong><span>{collect.place}{collect.time && `, ${collect.time}`}</span></li>}
          {selling.returns && <li><strong>{selling.return_days > 0 ? `Returns within ${selling.return_days} days` : "Returns"}</strong><span>{selling.returns}</span></li>}
        </ul>}
        <div className="actions">
          <button type="button" className="quiet" onClick={() => (setCollects(collect.on), setAreas(selling.areas.length > 0 ? selling.areas.map(draft) : [{ ...draft(), name: suggested.area ?? "" }]))}>
            Change delivery and returns…
          </button>
        </div>
      </section>
    );
  return (
    <section className="card" aria-labelledby="delivery">
      <h2 id="delivery">Delivery and returns</h2>
      <form ref={form} className="selling" method="post" onSubmit={save} noValidate>
        {error && <Notice error={error} />}
        {areas.map((one, index) => (
          <fieldset key={one.key} className="part three">
            <legend>Area {index + 1}</legend>
            {field(one, "name", "Name", "Such as a district or a city.", 60)}
            {field(one, "price", `Price (${currency})`, "What a shopper pays for delivery.", 10)}
            {field(one, "time", "How long it takes", "Such as 1 to 2 days.", 60)}
            <div className="actions">
              <button type="button" className="quiet" onClick={() => setAreas(areas.filter((other) => other !== one))}>
                Remove<span className="hidden-label"> {one.name || `area ${index + 1}`}</span>
              </button>
            </div>
          </fieldset>
        ))}
        {areas.length < MOST && (
          <div className="actions">
            <button type="button" className="quiet" onClick={() => setAreas([...areas, draft()])}>Add an area</button>
          </div>
        )}
        <fieldset className="part">
          <legend>Collecting</legend>
          <label className="check">
            <input type="checkbox" checked={collects} onChange={(event) => setCollects(event.target.checked)} />
            Shoppers can collect it themselves, for free
          </label>
          {collects && (
            <>
              <div className="field">
                <label htmlFor="area-place">Where?</label>
                <input id="area-place" name="place" type="text" defaultValue={collect.place} maxLength={200} aria-invalid={Boolean(wrong.place)} aria-describedby="area-place-hint" onChange={() => right("place")} />
                <p id="area-place-hint" className={wrong.place ? "problem" : "hint"}>{wrong.place || "So that a stranger finds it."}</p>
              </div>
              <div className="field">
                <label htmlFor="area-when">When? (only if you want)</label>
                <input id="area-when" name="when" type="text" defaultValue={collect.time} maxLength={60} />
              </div>
            </>
          )}
        </fieldset>
        <fieldset className="part">
          <legend>Returns</legend>
          <div className="field">
            <label htmlFor="area-returns">How does a shopper give something back?</label>
            <textarea id="area-returns" name="returns" rows={4} defaultValue={selling.returns || suggested.returns || ""} maxLength={2000} aria-describedby="area-returns-hint" />
            <p id="area-returns-hint" className="hint">For example: bring it back unused, with its box, to our shop. You get your money back the same way you paid.</p>
          </div>
          <div className="field">
            <label htmlFor="area-days">Days for returning something that is not wanted any more</label>
            <select id="area-days" name="days" defaultValue={selling.return_days} aria-describedby="area-days-hint">
              {[...new Set([0, 3, 7, 14, 30, 60, selling.return_days])].sort((a, b) => a - b).map((count) => (
                <option key={count} value={count}>{count === 0 ? "Not possible" : `${count} days`}</option>
              ))}
            </select>
            <p id="area-days-hint" className="hint">Damaged, wrong, or missing products can always be reported.</p>
          </div>
        </fieldset>
        <div className="field">
          <label htmlFor="area-hours">How long do you keep an order that is not paid?</label>
          <select id="area-hours" name="hours" defaultValue={selling.pay_hours} aria-describedby="area-hours-hint">
            {[...new Set([...HOURS, selling.pay_hours])].sort((a, b) => a - b).map((count) => <option key={count} value={count}>{hours(count)}</option>)}
          </select>
          <p id="area-hours-hint" className="hint">After that it ends by itself, and others can buy the pieces.</p>
        </div>
        <div className="actions">
          <button type="submit" disabled={busy}>{busy ? "One moment…" : "Save delivery and returns"}</button>
          <button type="button" className="quiet" onClick={() => (setAreas(null), setWrong({}), setError(null))}>Cancel</button>
        </div>
      </form>
    </section>
  );
}
