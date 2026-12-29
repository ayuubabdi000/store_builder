"use client";

import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { explain, textsFor, type Language } from "@/lib/language";

/** For an address that is not confirmed yet: why it matters, and a new link. Once credits are on, publishing does not wait for it. */
export function ConfirmAddress({ language, mail, creditsOn = false }: { language: Language; mail: boolean; creditsOn?: boolean }) {
  const all = textsFor(language);
  const t = all.account;
  const [state, setState] = useState<"ready" | "busy" | "sent">("ready");
  const [error, setError] = useState<ApiError | null>(null);

  async function send() {
    setState("busy");
    setError(null);
    const result = await callApi("POST", "/auth/confirm");
    setState(result.ok ? "sent" : "ready");
    if (!result.ok) setError(explain(all, result.error));
  }

  return (
    <>
      <p>{creditsOn ? t.whyConfirmOrders : t.whyConfirm}</p>
      {error && <Notice error={error} />}
      {!mail ? (
        <p>{t.mailOff}</p>
      ) : state === "sent" ? (
        <p className="success" role="status">{t.linkSent}</p>
      ) : (
        <div className="actions">
          <button type="button" disabled={state === "busy"} onClick={send}>{t.sendLink}</button>
        </div>
      )}
    </>
  );
}
