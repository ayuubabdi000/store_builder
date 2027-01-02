"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { tellMenu } from "@/lib/steps";

/** For somebody who chose the wrong answer. Nothing that was entered is lost (012, FR-1104). */
export function OtherWay({ path, to }: { path: string; to: "own" | "idea" }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function change() {
    setBusy(true);
    setError(null);
    const changed = await callApi("PUT", `${path}/own/way`, { way: to });
    if (!changed.ok) {
      setError(changed.error);
      return setBusy(false);
    }
    tellMenu();
    router.push(to === "own" ? `${path}/own/business` : `${path}/brief`);
    router.refresh(); // the menu has other steps now
  }

  return (
    <div className="other-way">
      {error && <Notice error={error} />}
      <p className="hint">
        {to === "own" ? "Do you sell already, and have your own products?" : "Do you only have an idea so far?"}{" "}
        <button type="button" className="quiet" disabled={busy} onClick={change}>
          {to === "own" ? "I already sell" : "Begin with an idea instead"}
        </button>
      </p>
    </div>
  );
}
