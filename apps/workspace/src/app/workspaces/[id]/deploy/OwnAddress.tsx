"use client";

import { ask } from "@/lib/ask";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, type ApiError, type Domain } from "@/lib/api";
import { day } from "@/lib/texts";
import { fromMoment } from "../TimeFields";

const PROBLEMS = {
  no_proof: "We do not see the line that proves it yet (step 2). After a change, this can take up to a day.",
  leads_nowhere: "The proof is there. But the address leads nowhere yet (step 3).",
  leads_elsewhere: "The proof is there. But the address leads to another server (step 3). Remove other lines of the kind A or AAAA for it.",
  taken: "Another store has proven this address already.",
};

/** Connects a web address that the owner has bought. */
export function OwnAddress({ path, first }: { path: string; first: Domain }) {
  const [seen, setSeen] = useState(first);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(method: string, target: string) {
    setBusy(true);
    const result = await callApi<Domain>(method, `${path}/domain${target}`);
    setBusy(false);
    setError(result.ok ? null : result.error);
    if (result.ok) setSeen(result.data);
  }

  const { address, state, problem } = seen;
  return (
    <section className="card" aria-labelledby="own-address">
      <h2 id="own-address">
        Your own web address {state && <span className={state === "works" && !problem ? "tag good" : "tag warn"}>{state === "works" && !problem ? "Works" : state === "lost" ? "Not connected any more" : "Not yet"}</span>}
      </h2>
      {error && <Notice error={error} />}
      {!address ? (
        <>
          <p>Your store is at <span className="address">{seen.old}</span>. If you have bought an address such as honeywick.com, your store can be there too. The present one goes on working.</p>
          {open ? (
            <PasswordForm
              button="Connect this address"
              cancel={() => setOpen(false)}
              send={async (password, form) => {
                const result = await callApi<Domain>("PUT", `${path}/domain`, { password, address: String(form.get("address")) });
                if (!result.ok) return result.error.fields?.address ? fromMoment("Write the address like honeywick.com.") : result.error;
                setSeen(result.data);
                setOpen(false);
                return null;
              }}
            >
              <label htmlFor="address">Your address</label>
              <input id="address" name="address" required maxLength={300} placeholder="honeywick.com" autoComplete="off" autoCapitalize="none" spellCheck={false} autoFocus />
            </PasswordForm>
          ) : (
            <div className="actions"><button type="button" className="quiet" onClick={() => setOpen(true)}>Connect an address…</button></div>
          )}
        </>
      ) : (
        <>
          {state === "works" && !problem ? (
            <p>Shoppers find your store at <a href={`https://${address}`} target="_blank" rel="noreferrer">{address}</a>. All old links go on working.</p>
          ) : (
            <>
              <p role="status">
                <strong className="address">{address}</strong>{" "}
                {problem ? PROBLEMS[problem] : "Do these steps where you bought the address. Then press the button."}
                {state === "works" && " If this does not change within a day, your store is only at its old address again."}
              </p>
              <ol>
                <li>Sign in where you bought the address, and look for “DNS”.</li>
                <li>
                  Add a line of the kind <strong>TXT</strong>. It proves that the address is yours.
                  <br />Name: <code className="address">{seen.record_name}</code>
                  <br />Value: <code className="address">{seen.record_value}</code>
                </li>
                <li>
                  Add a line of the kind <strong>A</strong> for the address itself, and one for <strong>www</strong>.
                  <br />Value: <code className="address">{seen.places.join(", ") || "Load this page again in a moment"}</code>
                </li>
              </ol>
              <p className="hint">Some companies want only the first part of a name, such as <code>_store-builder</code>. We also look by ourselves every hour.</p>
            </>
          )}
          {seen.looked_at && <p className="hint" suppressHydrationWarning>We looked last on {day(seen.looked_at)}.</p>}
          <div className="actions">
            {!(state === "works" && !problem) && <button type="button" disabled={busy} onClick={() => send("POST", "/look")}>{busy ? "Looking…" : "Look now"}</button>}
            <button type="button" className="quiet" disabled={busy} onClick={async () => (await ask(`Disconnect ${address}? Your store stays at its old address.`, "Yes, disconnect it", "No", true)) && void send("DELETE", "")}>
              Disconnect it
            </button>
          </div>
        </>
      )}
    </section>
  );
}
