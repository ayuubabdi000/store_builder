"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { TermsBox } from "@/components/AgreeTerms";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type Seen = { email: string; store: string; orders: boolean; products: boolean; has_account: boolean };

/** Joins a store as a helper, with an account that is there, or with a new one. */
export function InvitationWork({ language, email, terms }: { language: Language; email: string | null; terms: string | null }) {
  const all = textsFor(language);
  const t = all.helper;
  const router = useRouter();
  const asked = useRef(false);
  const key = useRef("");
  const [seen, setSeen] = useState<Seen | null>(null);
  const [over, setOver] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [short, setShort] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    key.current = window.location.hash.slice(1) || "-";
    void callApi<Seen>("POST", "/auth/helper/look", { key: key.current }).then((result) => {
      if (result.ok) setSeen(result.data);
      else if (result.error.code === "link_over") setOver(true);
      else setError(explain(all, result.error));
    });
  }, [all]);

  async function join(path: "accept" | "join", more: Record<string, unknown> = {}) {
    setBusy(true);
    setError(null);
    const result = await callApi<{ workspace_id: string }>("POST", `/auth/helper/${path}`, { key: key.current, ...more });
    if (result.ok) {
      router.replace(`/workspaces/${result.data.workspace_id}/${seen?.orders ? "orders" : "products"}`);
      return router.refresh();
    }
    setBusy(false);
    if (result.error.code === "link_over") setOver(true);
    else setError(explain(all, result.error));
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password"));
    const bad = password.length < 12 || password.length > 128;
    setShort(bad);
    if (bad) return event.currentTarget.querySelector<HTMLInputElement>("[name=password]")?.focus();
    if (terms && data.get("adult") !== "on") return setError({ code: "", message: all.legal.mustAgree, next_action: "", work_saved: false });
    void join("join", { password, language, ...(terms ? { terms, adult: true } : {}) });
  }

  if (over)
    return (
      <div className="account">
        <h1>{all.link.overTitle}</h1>
        <p>{t.over}</p>
        <Link href="/sign-in" className="text-link">{all.link.toSignIn}</Link>
      </div>
    );
  if (!seen)
    return (
      <div className="account">
        <h1>{t.title}</h1>
        {error ? <Notice error={error} /> : <p role="status">{all.link.looking}</p>}
      </div>
    );

  return (
    <div className="account">
      <h1>{fill(t.asks, { store: seen.store })}</h1>
      <p>{seen.orders && seen.products ? t.both : seen.orders ? t.orders : t.products}</p>
      {error && <Notice error={error} />}
      {email === seen.email ? (
        <button type="button" disabled={busy} onClick={() => join("accept")}>{busy ? all.form.busy : t.accept}</button>
      ) : seen.has_account ? (
        <>
          <p>{fill(email ? t.otherAccount : t.signInFirst, { email: seen.email })}</p>
          {!email && <Link href="/sign-in" className="pill" target="_blank">{all.link.toSignIn}</Link>}
          <button type="button" className="quiet" onClick={() => window.location.reload()}>{t.again}</button>
        </>
      ) : (
        <form method="post" onSubmit={save} noValidate>
          <p>{fill(t.newAccount, { email: seen.email })}</p>
          <input type="email" name="username" autoComplete="username" value={seen.email} readOnly hidden />
          <label htmlFor="password">{all.form.password}</label>
          <input id="password" name="password" type="password" maxLength={128} autoComplete="new-password" aria-invalid={short} aria-describedby="password-hint" />
          <p id="password-hint" className={short ? "problem" : "hint"}>{short ? all.form.wrongLength : all.form.twelve}</p>
          {terms && <TermsBox language={language} />}
          <button type="submit" disabled={busy}>{busy ? all.form.busy : t.join}</button>
        </form>
      )}
    </div>
  );
}
