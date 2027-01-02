"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type MailChoice } from "@/lib/api";
import { explain, textsFor, type Language } from "@/lib/language";

type State = { at: "looking" | "over" | "done" } | { at: "ask"; key: string; what: MailChoice };

/** One button first, because some programs open every link in an email by themselves. */
export function StopWork({ language }: { language: Language }) {
  const all = textsFor(language);
  const t = all.stopEmails;
  const [state, setState] = useState<State>({ at: "looking" });
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const [, key, what] = /^#([0-9a-f]{32})\.(orders|stock|week)$/.exec(window.location.hash) ?? [];
    setState(key && what ? { at: "ask", key, what: what as MailChoice } : { at: "over" });
  }, []);

  useEffect(() => {
    if (state.at === "done") title.current?.focus();
  }, [state.at]);

  async function stop() {
    if (state.at !== "ask") return;
    setBusy(true);
    const result = await callApi("POST", "/mail/stop", { key: state.key, what: state.what });
    setBusy(false);
    if (result.ok) setState({ at: "done" });
    else if (result.error.code === "link_over") setState({ at: "over" });
    else setError(explain(all, result.error));
  }

  return (
    <div className="account">
      <h1 ref={title} tabIndex={-1}>{t.title}</h1>
      {error && <Notice error={error} />}
      {state.at === "ask" && (
        <>
          <p>{t.text[state.what]}</p>
          <button type="button" disabled={busy} onClick={stop}>{busy ? all.form.busy : t.button}</button>
        </>
      )}
      {state.at === "done" && <><p role="status">{t.done}</p><p className="hint">{t.again}</p></>}
      {state.at === "over" && <><p>{t.over}</p><Link href="/sign-in" className="pill">{all.link.toSignIn}</Link></>}
    </div>
  );
}
