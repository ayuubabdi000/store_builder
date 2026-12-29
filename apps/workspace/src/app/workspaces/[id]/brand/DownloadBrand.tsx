"use client";

import { useState } from "react";
import { Notice } from "@/components/Notice";
import { saveFile, type ApiError } from "@/lib/api";

/** The whole brand on one or two pages, to print or to send to a designer. */
export function DownloadBrand({ path }: { path: string }) {
  const [error, setError] = useState<ApiError | null>(null);
  const [state, setState] = useState<"" | "busy" | "done">("");

  async function get() {
    setState("busy");
    const problem = await saveFile(`${path}/brand/pdf`, {}, "brand.pdf");
    setError(problem);
    setState(problem ? "" : "done");
  }

  return (
    <section className="card" aria-labelledby="pdf">
      <h2 id="pdf">Your brand as a file</h2>
      <p>Everything about your brand in one PDF, to print or to send to somebody.</p>
      {error && <Notice error={error} />}
      <div className="actions">
        <button type="button" className="quiet" disabled={state === "busy"} onClick={get}>
          {state === "busy" ? "One moment…" : "Download as PDF"}
        </button>
      </div>
      <p className="hint" role="status">{state === "done" && "Your file is ready. Look into your downloads."}</p>
    </section>
  );
}
