"use client";

import { useRouter } from "next/navigation";
import { useId, useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

type Added = { id: string; places: number; script: string };

/** Adds a server that the operator has bought. Its script holds a secret, so it is only shown here, and kept nowhere. */
export function AddServer() {
  const router = useRouter();
  const id = useId();
  const shown = useRef<HTMLTextAreaElement>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState<(Added & { name: string }) | null>(null);
  const [said, setSaid] = useState("");

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name")).trim();
    setBusy(true);
    setSaid("");
    const body = { name, address: String(data.get("address")).trim(), memory_gb: Number(data.get("memory_gb")) };
    const result = await callApi<Added>("POST", "/operator/servers", body);
    setBusy(false);
    setError(result.ok ? null : result.error);
    setAdded(result.ok ? { ...result.data, name } : null);
    if (result.ok) router.refresh();
  }

  async function copy() {
    if (!added) return;
    try {
      await navigator.clipboard.writeText(added.script);
      setSaid("Copied.");
    } catch {
      shown.current?.select();
      setSaid("Your browser did not allow it. The text is marked, so you can copy it yourself.");
    }
  }

  return (
    <>
      <form className="confirm" onSubmit={add}>
        {error && <Notice error={error} />}
        <label htmlFor={`${id}-name`}>Name</label>
        <input id={`${id}-name`} name="name" required maxLength={80} autoComplete="off" aria-describedby={`${id}-name-hint`} />
        <p id={`${id}-name-hint`} className="hint">Only for you, like “Second server”.</p>
        <label htmlFor={`${id}-address`}>IP address</label>
        <input id={`${id}-address`} name="address" required maxLength={15} inputMode="decimal" autoComplete="off" aria-describedby={`${id}-address-hint`} />
        <p id={`${id}-address-hint`} className="hint">Four numbers with points between them, like 203.0.113.20. The provider shows it.</p>
        <label htmlFor={`${id}-memory`}>Memory, in GB</label>
        <input id={`${id}-memory`} name="memory_gb" type="number" required min={3} max={1024} autoComplete="off" aria-describedby={`${id}-memory-hint`} />
        <p id={`${id}-memory-hint`} className="hint">As you bought it. 4 GB has room for 2 stores, and 8 GB for 6.</p>
        <div className="actions"><button type="submit" disabled={busy}>{busy ? "One moment…" : "Make its script"}</button></div>
      </form>
      {added && (
        <section className="confirm" aria-labelledby={`${id}-script-title`}>
          <h3 id={`${id}-script-title`}>The script for “{added.name}”</h3>
          <p className="notice">
            <strong>Do not show it to anybody.</strong> It holds the secret of this server. It is gone when you leave this page, and you get it
            again by adding the same address again.
          </p>
          <ol>
            <li>Take a server that is <strong>empty</strong>, with Ubuntu or Debian. The script closes every other way in, also SSH.</li>
            <li>Open its terminal as root, paste the whole script, and press Enter. Wait until it says “Done”.</li>
            <li>Store Builder then tests the server with an invented store. If that works, up to {added.places} {added.places === 1 ? "store" : "stores"} can go there.</li>
          </ol>
          <label htmlFor={`${id}-script`}>Script</label>
          <textarea id={`${id}-script`} ref={shown} readOnly rows={8} value={added.script} spellCheck={false} />
          <div className="actions"><button type="button" onClick={copy}>Copy the script</button></div>
          <p role="status" className="hint">{said}</p>
        </section>
      )}
    </>
  );
}
