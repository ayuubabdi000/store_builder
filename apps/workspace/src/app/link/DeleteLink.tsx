"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type DeleteNow } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type State = { at: "looking" | "sign_in" | "not_yours" | "over" | "gone" } | { at: "open"; now: DeleteNow };

/** The last page before a store is deleted for good. Opening it changes nothing (013, FR-1215). */
export function DeleteLink({ language, workspace, secret }: { language: Language; workspace: string; secret: string }) {
  const all = textsFor(language);
  const t = all.deleteStore;
  const path = `/workspaces/${encodeURIComponent(workspace)}`;
  const [state, setState] = useState<State>({ at: "looking" });
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let here = true;
    void callApi<DeleteNow>("GET", `${path}/deletion/now`).then((result) => {
      if (!here) return;
      if (result.ok) setState({ at: "open", now: result.data });
      else if (result.error.code === "signed_out") setState({ at: "sign_in" });
      else if (["not_found", "only_owner"].includes(result.error.code)) setState({ at: "not_yours" });
      else setError(explain(all, result.error));
    });
    return () => {
      here = false;
    };
  }, [path, all]);

  useEffect(() => {
    if (state.at !== "looking") title.current?.focus();
  }, [state.at]);

  async function press() {
    setBusy(true);
    setError(null);
    const result = await callApi("POST", `${path}/deletion/now/confirm`, { key: secret });
    setBusy(false);
    if (result.ok) setState({ at: "gone" });
    else if (result.error.code === "link_over") setState({ at: "over" });
    else setError(explain(all, result.error));
  }

  const heading = (text: string) => <h1 ref={title} tabIndex={-1}>{text}</h1>;
  if (state.at === "open") {
    const { name, products, orders, receipts, closed } = state.now;
    return (
      <div className="account">
        {heading(fill(t.title, { name }))}
        <p><strong>{t.forGood}</strong></p>
        <ul>
          <li>{fill(t.products, { count: String(products) })}</li>
          <li>{fill(t.orders, { count: String(orders) })}</li>
          <li>{fill(t.receipts, { count: String(receipts) })}</li>
          <li>{t.rest}</li>
        </ul>
        {receipts > 0 && <p>{t.keepReceipts} <Link href={`${path}/receipts`} target="_blank">{t.toReceipts}</Link></p>}
        <p className="hint">{t.copies}</p>
        {error && <Notice error={error} />}
        {closed.length > 0 && <p role="alert" className="problem">{t.closed}</p>}
        <button type="button" className="danger" disabled={busy || closed.length > 0} onClick={press}>{busy ? all.form.busy : t.button}</button>
        <Link href={`${path}/deploy`} className="pill light">{t.keep}</Link>
      </div>
    );
  }
  const words = {
    looking: [t.short, all.link.looking],
    sign_in: [t.signInTitle, t.signIn],
    not_yours: [t.notYoursTitle, t.notYours],
    over: [all.link.overTitle, all.link.over],
    gone: [t.goneTitle, t.gone],
  }[state.at] as [string, string];
  return (
    <div className="account">
      {heading(words[0])}
      {error ? <Notice error={error} /> : <p role="status">{words[1]}</p>}
      {state.at === "sign_in" && <Link href="/sign-in" className="pill">{all.link.toSignIn}</Link>}
      {["gone", "over", "not_yours"].includes(state.at) && <Link href="/workspaces" className="pill">{all.link.toStores}</Link>}
    </div>
  );
}
