"use client";

import { useState } from "react";
import { MayUse } from "@/components/MayUse";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Logo } from "@/lib/api";
import { ask } from "@/lib/ask";

type Props = { path: string; first: Logo | null; allowed: boolean; hasStore: boolean; changed?: (logo: Logo | null) => void };

/** The owner's own logo, in place of the name at the top of the store. */
export function LogoForm({ path, first, allowed, hasStore, changed }: Props) {
  const [logo, setLogo] = useState(first);
  const [mine, setMine] = useState(allowed);
  const [asked, setAsked] = useState(allowed);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const problem = error?.fields?.logo;

  async function run(work: () => Promise<ApiError | null>, done: string) {
    setBusy(true);
    setError(null);
    setSaved("");
    const failed = await work();
    setError(failed);
    if (!failed) setSaved(done);
    setBusy(false);
  }

  const send = (file: File) =>
    run(async () => {
      if (!asked) {
        const said = await callApi("POST", `${path}/own/photos-allowed`);
        if (!said.ok) return said.error;
        setAsked(true);
      }
      const sent = await callApi<Logo>("PUT", `${path}/logo`, file);
      if (sent.ok) {
        setLogo(sent.data);
        changed?.(sent.data);
      }
      return sent.ok ? null : sent.error;
    }, "Your logo is saved.");

  const remove = () =>
    run(async () => {
      const gone = await callApi("DELETE", `${path}/logo`);
      if (gone.ok) {
        setLogo(null);
        changed?.(null);
      }
      return gone.ok ? null : gone.error;
    }, "Your logo is removed. Your name is shown instead.");

  return (
    <section className="card logo-form" aria-labelledby="logo-title">
      <h2 id="logo-title">Your logo</h2>
      {error && !problem && <Notice error={error} />}
      {logo ? (
        // Private, so Next.js cannot fetch it.
        // eslint-disable-next-line @next/next/no-img-element
        <img src={`/api/v1${path}/images/${logo.id}/file`} width={logo.width} height={logo.height} alt="Your logo" />
      ) : (
        <p>You have no logo here. Your store shows your name in letters, which is fine too.</p>
      )}
      {!asked && <MayUse checked={mine} change={setMine} />}
      <div className="field">
        <label htmlFor="logo">{logo ? "Use another logo" : "Choose your logo"}</label>
        <p id="logo-hint" className="hint">
          JPEG, PNG, or WebP, at most 10 MB. A PNG with a see-through background looks best.
          {!mine && " Confirm first that you may use it."}
        </p>
        <input
          id="logo"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          disabled={busy || !mine}
          aria-invalid={Boolean(problem)}
          aria-describedby={`logo-hint${problem ? " logo-problem" : ""}`}
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) void send(file);
          }}
        />
        {problem && <p id="logo-problem" className="problem">{problem}</p>}
      </div>
      {logo && (
        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={async () => {
            if (await ask("Remove your logo? Your store then shows your name.", "Yes, remove it", "No", true)) void remove();
          }}
        >
          Remove
        </button>
      )}
      <p role="status" className={saved ? "success" : "hint"}>
        {busy ? "One moment…" : saved && `${saved}${hasStore ? " Shoppers see this after you update your store." : ""}`}
      </p>
    </section>
  );
}
