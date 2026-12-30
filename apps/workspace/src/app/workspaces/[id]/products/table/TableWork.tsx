"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { LossQuestion } from "@/components/LossQuestion";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Loss, type TableLook } from "@/lib/api";
import { priced } from "@/lib/money";
import { fromMoment } from "../../TimeFields";

const MOST_BYTES = 1_000_000;
const count = (number: number, one: string, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;
const rowsOf = (rows: number[]) => (rows.length === 1 ? `Row ${rows[0]}` : `Rows ${rows[0]} to ${rows.at(-1)}`);

/** Looks at a table first, and saves it only after a second press. */
export function TableWork({ path }: { path: string }) {
  const input = useRef<HTMLInputElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [look, setLook] = useState<TableLook | null>(null);
  const [change, setChange] = useState(true);
  const [saved, setSaved] = useState<{ added: number; changed: number } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [losses, setLosses] = useState<Loss[] | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (look || saved) title.current?.focus();
  }, [look, saved]);

  async function read(chosen: File | undefined) {
    setSaved(null);
    setLook(null);
    setError(null);
    setLosses(null);
    setChange(true); // a choice counts for one table only
    if (!chosen) return;
    if (chosen.size > MOST_BYTES) return setError(fromMoment("This file is too large. At most 1 megabyte is possible."));
    setFile(chosen);
    setBusy(true);
    const result = await callApi<TableLook>("POST", `${path}/products/table/look`, chosen);
    setBusy(false);
    if (result.ok) setLook(result.data);
    else setError(result.error);
  }

  async function save(agreed?: number) {
    if (!file || !look) return;
    setBusy(true);
    const known = change ? "change" : "leave";
    const result = await callApi<{ added: number; changed: number }>("POST", `${path}/products/table?mark=${look.mark}&known=${known}${agreed === undefined ? "" : `&loss_agreed=${agreed}`}`, file);
    setBusy(false);
    setLosses(result.ok ? null : (result.error.losses ?? null));
    if (!result.ok && result.error.losses) return setError(null);
    if (!result.ok) return setError(result.error);
    setError(null);
    setLook(null);
    setSaved(result.data);
    if (input.current) input.current.value = "";
  }

  function giveBack(wrong: string) {
    const address = URL.createObjectURL(new Blob([wrong], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = address;
    link.download = "to-correct.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(address), 60_000);
  }

  const fresh = look?.products.filter((one) => one.is_new) ?? [];
  const known = look?.products.filter((one) => !one.is_new) ?? [];
  const different = known.filter((one) => one.differences.length > 0);
  const todo = fresh.length + (change ? different.length : 0);
  const tooMany = look !== null && fresh.length > look.room;

  return (
    <section className="card" aria-labelledby="file-title">
      <h2 id="file-title">Your table</h2>
      <label htmlFor="file">CSV file, up to 1 megabyte</label>
      <input ref={input} id="file" type="file" accept=".csv,text/csv" disabled={busy} onChange={(event) => void read(event.target.files?.[0])} />
      <p role="status" className="hint">{busy ? "One moment…" : ""}</p>
      {error && <Notice error={error} />}

      {saved && (
        <div className="success">
          <h3 ref={title} tabIndex={-1}>Saved: {count(saved.added, "new product")}, {saved.changed} changed</h3>
          <p>
            {saved.added > 0 ? "New products are suggestions. " : ""}
            <Link href={`${path}/products`}>{saved.added > 0 ? "Look at them, then approve them" : "Back to your products"}</Link>.
          </p>
        </div>
      )}

      {look && (
        <>
          <h3 ref={title} tabIndex={-1}>
            Nothing is saved yet: {count(fresh.length, "new product")}, {count(known.length, "known one")}, {count(look.mistakes.length, "mistake")}
          </h3>

          {look.mistakes.length > 0 && (
            <>
              <h4>Mistakes</h4>
              <p>These rows are left out. Correct them in the small file, and bring in only that one afterwards.</p>
              <ul className="plain-list">
                {look.mistakes.map((one, index) => (
                  <li key={index}><strong>Row {one.row}{one.column && `, ${one.column}`}</strong><span>{one.text}</span></li>
                ))}
              </ul>
              <div className="actions">
                <button type="button" className="quiet" onClick={() => giveBack(look.wrong)}>Download the rows to correct</button>
              </div>
            </>
          )}

          {fresh.length > 0 && (
            <>
              <h4>New</h4>
              <ul className="plain-list">
                {fresh.map((one) => (
                  <li key={one.rows[0]}>
                    <strong>{one.name}</strong>
                    <span>
                      {one.versions > 0 && "From "}{priced(one.price_minor, look.currency)}, {one.category}
                      {one.versions > 0 && `, ${count(one.versions, "version")}`}
                      {one.pieces !== null && `, ${count(one.pieces, "piece")}`}
                    </span>
                    <span className="hint">{rowsOf(one.rows)}</span>
                  </li>
                ))}
              </ul>
            </>
          )}

          {known.length > 0 && (
            <>
              <h4>There already</h4>
              {different.length === 0 ? (
                <p>{count(known.length, "product is", "products are")} exactly the same.</p>
              ) : (
                <>
                  <label className="check">
                    <input type="checkbox" checked={change} onChange={(event) => { setLosses(null); setChange(event.target.checked); }} /> Change them as in the table
                  </label>
                  <p className="hint">Products that shoppers can buy already change at once.</p>
                  <ul className="plain-list">
                    {different.map((one) => (
                      <li key={one.rows[0]}>
                        <strong>{one.name}</strong>
                        {one.differences.map((part) => (
                          <span key={part.what}>
                            {part.what}: <s><span className="hidden-label">before: </span>{part.before || "nothing"}</s>{" "}
                            <span className="hidden-label">now: </span>{part.after || "nothing"}
                          </span>
                        ))}
                        <span className="hint">{rowsOf(one.rows)}</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </>
          )}

          {tooMany && (
            <p className="problem">
              A store can have 100 products. {look.room === 0 ? "No new one fits" : `Only ${count(look.room, "new one")} still ${look.room === 1 ? "fits" : "fit"}`}.
              Take some rows out of your table, or remove products first.
            </p>
          )}
          {losses && <LossQuestion losses={losses} busy={busy} agree={save} back={() => setLosses(null)} />}
          <div className="actions">
            <button type="button" disabled={busy || tooMany || todo === 0} onClick={() => save()}>
              {todo === 0 ? "Nothing to save" : `Save ${count(todo, "product")}`}
            </button>
          </div>
        </>
      )}
    </section>
  );
}
