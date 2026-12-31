"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { AccountForm } from "@/components/AccountForm";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";
import { DeleteLink } from "./DeleteLink";

type Seen = { kind: "confirm" | "password" | "new_email" | "invite" | "join" | "delete_store"; email: string; workspace_id?: string };
type State =
  | { at: "looking" }
  | { at: "over" }
  | { at: "open"; key: string; seen: Seen }
  | { at: "used"; key: string; seen: Seen };

export function LinkWork({ language, terms }: { language: Language; terms?: string | null }) {
  const all = textsFor(language);
  const t = all.link;
  const router = useRouter();
  const [state, setState] = useState<State>({ at: "looking" });
  const [error, setError] = useState<ApiError | null>(null);
  const [short, setShort] = useState(false);
  const [busy, setBusy] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  const asked = useRef(false);

  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    const key = window.location.hash.slice(1);
    // Out of the address at once, so that nobody finds it there or in the history.
    window.history.replaceState(null, "", window.location.pathname);
    void callApi<Seen>("POST", "/auth/links/look", { key: key || "-" }).then((result) => {
      if (result.ok) setState({ at: "open", key, seen: result.data });
      else if (result.error.code === "link_over") setState({ at: "over" });
      else setError(explain(all, result.error));
    });
  }, [all]);

  // A second link in the same tab changes only what comes after #, which does not load the page.
  useEffect(() => {
    const again = () => window.location.hash.length > 1 && window.location.reload();
    window.addEventListener("hashchange", again);
    return () => window.removeEventListener("hashchange", again);
  }, []);

  useEffect(() => {
    if (state.at === "used" || state.at === "over") title.current?.focus();
  }, [state.at]);

  async function use(password?: string) {
    if (state.at !== "open") return;
    setBusy(true);
    setError(null);
    const body = { key: state.key, ...(password === undefined ? {} : { password }) };
    const result = await callApi<Seen>("POST", "/auth/links", body);
    if (result.ok && result.data.kind === "join") {
      router.replace("/workspaces");
      return router.refresh();
    }
    setBusy(false);
    if (result.ok) setState({ ...state, at: "used" });
    else if (result.error.code === "link_over") setState({ at: "over" });
    else setError(explain(all, result.error));
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const field = event.currentTarget.elements.namedItem("password") as HTMLInputElement;
    const bad = field.value.length < 12 || field.value.length > 128;
    setShort(bad);
    if (bad) field.focus();
    else void use(field.value);
  }

  if (state.at === "open" && state.seen.kind === "invite")
    return <AccountForm mode="register" language={language} terms={terms} invitation={{ key: state.key, email: state.seen.email }} />;

  if (state.at === "open" && state.seen.workspace_id)
    return <DeleteLink language={language} workspace={state.seen.workspace_id} secret={state.key} />;

  const heading = (text: string) => <h1 ref={title} tabIndex={-1}>{text}</h1>;
  if (state.at === "looking")
    return (
      <div className="account">
        {heading(t.title)}
        {error ? <Notice error={error} /> : <p role="status">{t.looking}</p>}
      </div>
    );
  if (state.at === "over")
    return (
      <div className="account">
        {heading(t.overTitle)}
        <p>{t.over}</p>
        <Link href="/forgot" className="text-link">{t.newLink}</Link>
        <Link href="/sign-in" className="text-link">{t.toSignIn}</Link>
      </div>
    );

  const { kind, email } = state.seen;
  if (state.at === "used")
    return (
      <div className="account">
        {heading(kind === "password" ? t.saved : kind === "confirm" ? t.confirmed : fill(t.changed, { email }))}
        {kind === "password" ? (
          <Link href="/sign-in" className="pill">{t.toSignIn}</Link>
        ) : (
          <Link href="/workspaces" className="pill">{t.toStores}</Link>
        )}
      </div>
    );
  const joins = kind === "join";
  if (kind === "password" || joins)
    return (
      <div className="account">
        {heading(joins ? t.joinTitle : t.passwordTitle)}
        <p>{fill(joins ? t.joinText : t.passwordText, { email })}</p>
        <form method="post" onSubmit={save} noValidate>
          {error && <Notice error={error} />}
          {/* Lets a password manager save it for the right account. */}
          <input type="email" name="username" autoComplete="username" value={email} readOnly hidden />
          <label htmlFor="password">{joins ? all.form.yourPassword : all.form.newPassword}</label>
          <input
            id="password"
            name="password"
            type="password"
            maxLength={128}
            autoComplete={joins ? "current-password" : "new-password"}
            aria-invalid={short}
            aria-describedby="password-hint"
          />
          <p id="password-hint" className={short ? "problem" : "hint"}>
            {short ? all.form.wrongLength : all.form.twelve}
          </p>
          <button type="submit" disabled={busy}>{busy ? all.form.busy : joins ? t.joinButton : t.passwordButton}</button>
        </form>
        {joins && <Link href="/forgot" className="text-link">{all.signIn.forgot}</Link>}
      </div>
    );
  return (
    <div className="account">
      {heading(t.confirmTitle)}
      {error && <Notice error={error} />}
      <p>{fill(t.confirmText, { email })}</p>
      <button type="button" disabled={busy} onClick={() => use()}>{busy ? all.form.busy : t.confirmButton}</button>
    </div>
  );
}
