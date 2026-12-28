"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Selling } from "@/lib/api";
import { fromMoment } from "../TimeFields";

const shown = (rate: number) => String(rate / 100);

/** What the owner says about tax. Store Builder suggests no rate. */
export function TaxForm({ path, selling }: { path: string; selling: Selling }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const { tax } = selling;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name)).trim();
    const typed = text("rate").replace(",", ".") || "0";
    const rate = /^\d{1,2}(\.\d{1,2})?$/.test(typed) ? Math.round(Number(typed) * 100) : NaN;
    if (Number.isNaN(rate) || rate > 5000) return setError(fromMoment("Write the rate like 5 or 7.5, up to 50."));
    setBusy(true);
    const result = await callApi("PUT", `${path}/selling/tax`, {
      rate, number: text("number"), address: text("address"), revision: selling.revision,
    });
    setBusy(false);
    setError(result.ok ? null : result.error);
    if (!result.ok) return;
    setOpen(false);
    router.refresh();
  }

  return (
    <section className="card" aria-labelledby="tax">
      <h2 id="tax">Receipts and tax</h2>
      <p>
        Every paid real order gets a receipt by itself. Your prices always include the tax, so nothing gets more expensive. Ask an accountant
        which rate is right for you, and how long you must keep receipts.
      </p>
      {!open ? (
        <>
          <p><strong>{tax.rate ? `${shown(tax.rate)}% tax` : "No tax on your receipts"}</strong>{tax.number && `, tax number ${tax.number}`}</p>
          <div className="actions"><button type="button" className="quiet" onClick={() => setOpen(true)}>Change receipts and tax…</button></div>
        </>
      ) : (
        <form className="confirm" onSubmit={save}>
          {error && <Notice error={error} />}
          <label htmlFor="tax-rate">Tax rate in percent</label>
          <input id="tax-rate" name="rate" inputMode="decimal" defaultValue={tax.rate ? shown(tax.rate) : ""} maxLength={5} autoComplete="off" aria-describedby="tax-rate-hint" autoFocus />
          <p id="tax-rate-hint" className="hint">Empty means no tax. It counts for orders from now on. Single products can be without tax: open them under “Products”.</p>
          <label htmlFor="tax-number">Your tax number</label>
          <input id="tax-number" name="number" defaultValue={tax.number} maxLength={40} autoComplete="off" />
          <label htmlFor="tax-address">Your address for receipts</label>
          <textarea id="tax-address" name="address" defaultValue={tax.address} maxLength={300} rows={3} aria-describedby="tax-address-hint" />
          <p id="tax-address-hint" className="hint">Whoever gets a receipt sees both. Your name comes from your contact page.</p>
          <div className="actions">
            <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
            <button type="button" className="quiet" onClick={() => setOpen(false)}>Cancel</button>
          </div>
        </form>
      )}
    </section>
  );
}
