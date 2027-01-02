"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { useSide } from "@/components/StoreSide";
import { callApi, type ApiError, type Brand, type Logo, type OwnStore } from "@/lib/api";
import { isLight } from "@/lib/colors";
import { CURRENCIES } from "@/lib/currencies";
import { unsavedBusiness } from "@/lib/unsaved";
import { LogoForm } from "../../brand/LogoForm";

export function BusinessForm({ path, brand, first, hasStore }: { path: string; brand: Brand | null; first: OwnStore; hasStore: boolean }) {
  const router = useRouter();
  const form = useRef<HTMLFormElement>(null);
  const [said, setSaid] = useState({ ...first.business, color: first.business.color ?? first.logo?.colors[0] ?? first.colors[0]! });
  const [chosen, setChosen] = useState(first.business.color !== null);
  const [logo, setLogo] = useState(first.logo);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  // A light color is made darker by the server, so the sketch waits for that one.
  const colors = brand && { ...brand.colors, ...(isLight(said.color) ? {} : { primary: said.color }) };
  useSide({ logo, name: said.name, ...(brand && colors && { brand: { name: said.name, tagline: said.what, font: brand.font, colors } }) });

  // What was typed and not sent yet survives a reload.
  useEffect(() => {
    const waiting = unsavedBusiness.read(path);
    if (waiting) setSaid((now) => ({ ...now, ...waiting, color: waiting.color ?? now.color }));
  }, [path]);
  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [problems]);

  function change(more: Partial<typeof said>) {
    const now = { ...said, ...more };
    setSaid(now);
    unsavedBusiness.write(path, now);
  }

  function useLogo(next: Logo | null) {
    setLogo(next);
    if (next?.colors[0] && !chosen) change({ color: next.colors[0] }); // never over a color that somebody chose
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const wrong: Record<string, string> = {};
    if (said.name.trim().length < 2) wrong.name = "Write the name of your business.";
    if (said.what.trim().length < 2) wrong.what = "A few words are enough, like “Dresses and bags”.";
    if (!said.phone.trim()) wrong.phone = "Shoppers need a number to reach you.";
    setProblems(wrong);
    setError(null);
    if (Object.keys(wrong).length > 0) return;
    setBusy(true);
    const saved = await callApi<OwnStore>("PUT", `${path}/own/business`, said);
    if (saved.ok) {
      unsavedBusiness.write(path, null);
      return router.push(`${path}/own/products`);
    }
    setBusy(false);
    if (saved.error.fields) {
      // The server's words begin with "Value error, ", which nobody needs.
      setProblems(Object.fromEntries(Object.entries(saved.error.fields).map(([name, text]) => [name, text.replace(/^Value error, /, "")])));
    } else setError(saved.error);
  }

  function field(name: "name" | "what" | "phone" | "country", label: string, max: number, hint = "", more = {}) {
    return (
      <div className="field">
        <label htmlFor={`own-${name}`}>{label}</label>
        {hint && <p id={`own-${name}-hint`} className="hint">{hint}</p>}
        <input
          id={`own-${name}`}
          maxLength={max}
          value={said[name]}
          aria-invalid={Boolean(problems[name])}
          aria-describedby={[hint && `own-${name}-hint`, problems[name] && `own-${name}-problem`].filter(Boolean).join(" ") || undefined}
          onChange={(event) => change({ [name]: event.target.value })}
          {...more}
        />
        {problems[name] && <p id={`own-${name}-problem`} className="problem">{problems[name]}</p>}
      </div>
    );
  }

  const choices = [...new Set([...(logo?.colors ?? []), said.color, ...first.colors])];

  return (
    <>
      <form ref={form} id="business" onSubmit={send} noValidate>
        <section className="card">
          {field("name", "Name of your business", 80, "", { autoComplete: "organization" })}
          {field("what", "What do you sell?", 80, "A few words are enough. Shoppers read them below your name.")}
          {field("phone", "WhatsApp or phone", 40, "Begin with + and the number of your country, like +252 61 2345678.", { type: "tel", inputMode: "tel", autoComplete: "tel" })}
          <label className="check">
            <input type="checkbox" checked={said.whatsapp} onChange={(event) => change({ whatsapp: event.target.checked })} />
            Shoppers can write to this number on WhatsApp
          </label>
          <details>
            <summary>Country and currency: {said.country}, {said.currency}</summary>
            {field("country", "Country of your customers", 60)}
            <div className="field">
              <label htmlFor="own-currency">Currency for prices</label>
              <select id="own-currency" value={said.currency} onChange={(event) => change({ currency: event.target.value })}>
                {CURRENCIES.map(([code, name]) => <option key={code} value={code}>{name} ({code})</option>)}
              </select>
            </div>
          </details>
        </section>
      </form>

      <LogoForm path={path} first={logo} allowed={first.photos_allowed} hasStore={hasStore} changed={useLogo} />

      <section className="card" aria-labelledby="color-title">
        <h2 id="color-title">Main color</h2>
        <p className="hint">{logo?.colors.length ? "The first ones come from your logo." : "For buttons and links in your store. With a logo, we suggest its colors."}</p>
        <div className="color-choices" role="group" aria-labelledby="color-title">
          {choices.map((color) => (
            <button
              key={color}
              type="button"
              className="color-choice"
              style={{ background: color }}
              aria-label={`Color ${color}`}
              aria-pressed={color === said.color}
              onClick={() => {
                setChosen(true);
                change({ color });
              }}
            />
          ))}
          <label className="other-color">
            Another color
            <input
              type="color"
              value={said.color}
              onChange={(event) => {
                setChosen(true);
                change({ color: event.target.value });
              }}
            />
          </label>
        </div>
        {isLight(said.color) && <p className="hint" role="status">This color is light. Your store uses a darker one of the same kind, so that words on it can be read.</p>}
      </section>

      {error && <Notice error={error} />}
      <div className="finish">
        <button type="submit" form="business" disabled={busy}>{busy ? "One moment…" : "Next: your products"}</button>
      </div>
    </>
  );
}
