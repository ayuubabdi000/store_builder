"use client";

import { ask } from "@/lib/ask";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { callApi } from "@/lib/api";

/** Deletes a shopper's name and email address before the 30 days are over. */
export function ForgetButton({ path, number }: { path: string; number: number }) {
  const router = useRouter();
  const [state, setState] = useState<"ready" | "busy" | "failed">("ready");

  async function forget() {
    if (!(await ask(`Delete the name and email address of order ${number}? The order stays.`, "Yes, delete", "No", true))) return;
    setState("busy");
    const result = await callApi("POST", `${path}/orders/${number}/forget`);
    if (!result.ok) return setState("failed");
    router.refresh();
  }

  return (
    <>
      <button type="button" className="quiet" disabled={state === "busy"} onClick={forget}>
        Delete details<span className="hidden-label"> of order {number}</span>
      </button>
      {state === "failed" && <span role="alert">That did not work. Try again.</span>}
    </>
  );
}
