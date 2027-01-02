"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { wanted } from "@/lib/goOn";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type Props = { idea: NonNullable<Plan["idea"]>; runs: boolean; /** What the business plan costs, in credits. */ price: number | undefined; language: Language };

/** An idea that waits: first for a plan, and then it goes on. */
export function GoOn({ idea, runs, price, language }: Props) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan.idea;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const looked = useRef(false);
  const store = `/workspaces/${idea.workspace_id}`;
  const count = String(idea.photos);

  const begin = useCallback(async () => {
    setBusy(true);
    const started = await callApi("POST", `${store}/jobs`, { kind: "create_store" }, price);
    // Somebody pressed twice, or in another window. Then it is on its way already.
    if (started.ok || started.error.code === "job_running") return router.push(`${store}/generate`);
    setError(explain(all, started.error));
    setBusy(false);
  }, [all, price, router, store]);

  useEffect(() => {
    if (!runs || looked.current) return;
    looked.current = true;
    if (wanted(idea.workspace_id)) void begin(); // they have pressed the button, with this price on it
  }, [runs, idea.workspace_id, begin]);

  return (
    <section className="card" aria-labelledby="idea">
      <h2 id="idea">{runs ? t.goOnTitle : t.title}</h2>
      <p role="status">
        {idea.photos === 0 ? t.saved : fill(idea.photos === 1 ? t.savedPhoto : t.savedPhotos, { count })} {runs ? t.goOn : t.choose}
      </p>
      {error && <Notice error={error} />}
      {runs && (
        <div className="actions">
          <button type="button" disabled={busy} onClick={begin}>
            {busy ? all.form.busy : t.begin}
            {price !== undefined && !busy && <span className="price">{fill(t.price, { count: String(price) })}</span>}
          </button>
        </div>
      )}
    </section>
  );
}
