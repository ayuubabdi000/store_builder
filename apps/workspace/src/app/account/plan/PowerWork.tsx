"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Power, type StorePower } from "@/lib/api";
import { dayIn, explain, fill, textsFor, type Language } from "@/lib/language";
import { priced } from "@/lib/money";

type Shared = { language: Language; busy: boolean; send: (method: "POST" | "PUT", path: string, body?: object) => void };

/** Which store has the reserved power, and asking for a server that only one store uses (015). */
export function PowerWork({ power, reason, language }: { power: Power; reason: string; language: Language }) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan.power;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(method: "POST" | "PUT", path: string, body?: object) {
    setBusy(true);
    const result = await callApi<Power>(method, path, body);
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    if (result.ok) router.refresh();
  }

  const shared = { language, busy, send };
  const left = power.reserved - power.stores.filter((one) => one.chosen).length;
  return (
    <>
      <section className="card" aria-labelledby="power">
        <h2 id="power">{t.title}</h2>
        {power.reserved > 0 && <p>{fill(t.left, { count: String(power.reserved) })}</p>}
        {error && <Notice error={error} />}
        <ul className="plain-list">
          {power.stores.map((one) => <OneStore key={one.workspace_id} one={one} canGive={left > 0} {...shared} />)}
        </ul>
      </section>
      <section className="card" aria-labelledby="own-server">
        <h2 id="own-server">{t.serverTitle}</h2>
        <p>{t.serverText}</p>
        <ul className="plain-list">
          {power.stores.map((one) => <OwnServer key={one.workspace_id} one={one} howToPay={power.how_to_pay} reason={reason} {...shared} />)}
        </ul>
      </section>
    </>
  );
}

function OneStore({ one, canGive, language, busy, send }: Shared & { one: StorePower; canGive: boolean }) {
  const t = textsFor(language).plan.power;
  const path = `/workspaces/${one.workspace_id}/power`;
  return (
    <li>
      <strong>{one.name}: {t.names[one.power]}</strong>
      {one.power === "waits" && <span>{one.online ? t.waits : t.offline}</span>}
      {one.chosen && one.fixed_until && <span className="hint">{fill(t.fixed, { date: dayIn(language, one.fixed_until) })}</span>}
      {one.chosen && !one.fixed_until && <button type="button" className="quiet" aria-label={`${t.take}: ${one.name}`} disabled={busy} onClick={() => send("PUT", path, { reserved: false })}>{t.take}</button>}
      {!one.chosen && canGive && one.power === "shared" && <button type="button" aria-label={`${t.give}: ${one.name}`} disabled={busy} onClick={() => send("PUT", path, { reserved: true })}>{t.give}</button>}
    </li>
  );
}

function OwnServer({ one, howToPay, reason, language, busy, send }: Shared & { one: StorePower; howToPay: string | null; reason: string }) {
  const { plan } = textsFor(language);
  const t = plan.power;
  const id = useId();
  const path = `/workspaces/${one.workspace_id}/own-server`;
  const asked = one.server;
  const pays = asked?.state === "offered" && asked.reference === null;
  const values = {
    price: asked?.price_minor && asked.currency ? priced(asked.price_minor, asked.currency) : "",
    months: String(asked?.months ?? ""),
    reference: asked?.reference ?? "",
    date: asked?.until ? dayIn(language, asked.until) : "",
    why: asked?.why ?? "",
  };

  function paid(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    send("POST", `${path}/payment`, { reference: String(new FormData(event.currentTarget).get("reference")).trim() });
  }

  return (
    <li>
      <strong>{one.name}</strong>
      {asked && <span>{fill(t.serverStates[asked.state === "offered" && asked.reference ? "checking" : asked.state], values)}</span>}
      {pays && asked.why && <span className="notice">{fill(t.serverNotFound, values)}</span>}
      {pays && howToPay === null && <span>{t.serverNoWay}</span>}
      {pays && howToPay !== null && (
        <form className="confirm" onSubmit={paid}>
          <p>{plan.how}</p>
          <p className="lines address">{howToPay}</p>
          <p>{plan.reason} <strong>{reason}</strong></p>
          <div className="field">
            <label htmlFor={id}>{plan.reference}</label>
            <input id={id} name="reference" required minLength={4} maxLength={60} autoComplete="off" aria-describedby={`${id}-hint`} />
            <p id={`${id}-hint`} className="hint">{plan.referenceHint}</p>
          </div>
          <button type="submit" disabled={busy}>{plan.send}</button>
        </form>
      )}
      {(!asked || ["given", "refused", "ended"].includes(asked.state)) && (
        <button type="button" className="quiet" aria-label={`${asked?.state === "given" ? t.serverMore : t.serverAsk}: ${one.name}`} disabled={busy} onClick={() => send("POST", path)}>
          {asked?.state === "given" ? t.serverMore : t.serverAsk}
        </button>
      )}
    </li>
  );
}
