"use client";

import { useState } from "react";
import { Notice } from "@/components/Notice";
import { saveFile, type ApiError } from "@/lib/api";

/** All papers for printing, and one table with the sums. */
export function DownloadMonth({ path, month }: { path: string; month: string }) {
  const [error, setError] = useState<ApiError | null>(null);
  const [state, setState] = useState<"" | "busy" | "done">("");

  async function get() {
    setState("busy");
    const problem = await saveFile(`${path}/receipts/download`, { month }, `receipts-${month}.zip`);
    setError(problem);
    setState(problem ? "" : "done");
  }

  return (
    <>
      {error && <Notice error={error} />}
      <div className="actions">
        <button type="button" disabled={state === "busy"} onClick={get}>{state === "busy" ? "One moment…" : "Download this month"}</button>
      </div>
      <p className="hint" role="status">
        {state === "done" ? "Your file is ready. Look into your downloads." : "One file with all receipts for printing, and a table for your accountant."}
      </p>
    </>
  );
}
