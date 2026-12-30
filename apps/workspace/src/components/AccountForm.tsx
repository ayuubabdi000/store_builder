"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { TermsBox } from "@/components/AgreeTerms";
import { CodeForm } from "@/components/CodeForm";
import { Notice } from "@/components/Notice";
import { SecretField } from "@/components/SecretField";
import { callApi, type ApiError, type User } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type Fields = { email?: string; password?: string };
type Props = {
  mode: "sign-in" | "register";
  language: Language;
  /** From a personal invitation: its key, and the address that it is for. */
  invitation?: { key: string; email: string };
  byInvitation?: boolean;
  /** Everybody may join, and finishes with a link from a message. */
  open?: boolean;
  /** The version of the terms that is in force. */
  terms?: string | null;
};

export function AccountForm({ mode, language, invitation, byInvitation, open, terms }: Props) {
  const router = useRouter();
  const [fields, setFields] = useState<Fields>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState("");
  const [ticket, setTicket] = useState(""); // the password was right, and a code is missing
  const sentTitle = useRef<HTMLHeadingElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const t = textsFor(language);
  const isNew = mode === "register";
  const words = isNew ? t.register : t.signIn;

  // Move to the first field that needs fixing, so keyboard and screen reader users find it.
  useEffect(() => {
    form.current?.querySelector<HTMLInputElement>("[aria-invalid=true]")?.focus();
  }, [fields]);

  useEffect(() => {
    if (sentTo) sentTitle.current?.focus();
  }, [sentTo]);

  function check(email: string, password: string): Fields {
    const problems: Fields = {};
    if (!/^\S+@\S+\.\S+$/.test(email)) problems.email = t.form.wrongEmail;
    if (!password) problems.password = t.form.noPassword;
    else if (isNew && password.length < 12) problems.password = t.form.twelve;
    return problems;
  }

  function enter() {
    router.replace("/workspaces");
    router.refresh();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = invitation?.email ?? String(data.get("email")).trim();
    const password = String(data.get("password"));
    const problems = check(email, password);
    setFields(problems);
    setError(null);
    if (problems.email || problems.password) return;
    if (isNew && terms && data.get("adult") !== "on") {
      setError({ code: "", message: t.legal.mustAgree, next_action: "", work_saved: false });
      return;
    }

    setBusy(true);
    const more = isNew ? { language, ...(invitation ? { invite: invitation.key } : {}), ...(terms ? { terms, adult: true } : {}) } : {};
    const result = await callApi<User | { ticket: string } | null>("POST", `/auth/${mode}`, { email, password, ...more });
    if (result.ok && !result.data) return setSentTo(email); // the rest is in a message
    if (result.ok && result.data && "ticket" in result.data) {
      setBusy(false);
      return setTicket(result.data.ticket);
    }
    if (result.ok) return enter();
    setBusy(false);
    if (result.error.fields) {
      setFields({
        email: result.error.fields.email && t.form.wrongEmail,
        password: result.error.fields.password && t.form.wrongLength,
      });
    }
    setError(explain(t, result.error));
  }

  if (ticket) return <CodeForm ticket={ticket} language={language} done={enter} again={() => setTicket("")} />;

  if (sentTo)
    return (
      <div className="account">
        <h1 ref={sentTitle} tabIndex={-1}>{t.forgot.sentTitle}</h1>
        <p>{fill(t.register.sent, { email: sentTo })}</p>
        <p className="hint">{t.register.sentHint}</p>
        <Link href="/sign-in" className="text-link">{t.forgot.back}</Link>
      </div>
    );

  return (
    <div className="account">
      <h1>{words.title}</h1>
      {language !== "en" && <p className="hint">{t.onlyEnglish}</p>}
      {!isNew && open && <p className="hint">{t.signIn.first}</p>}
      {isNew && (
        <p className="success">
          {t.register.honest}
          {byInvitation && !invitation && ` ${t.register.byInvitation}`}
        </p>
      )}
      <form ref={form} method="post" onSubmit={submit} noValidate>
        {error && <Notice error={error} />}
        {invitation ? (
          <p>
            {t.register.invited} <strong className="address">{invitation.email}</strong>
          </p>
        ) : (
          <>
            <label htmlFor="email">{t.form.email}</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              aria-invalid={Boolean(fields.email)}
              aria-describedby={fields.email ? "email-problem" : undefined}
            />
            {fields.email && <p id="email-problem" className="problem">{fields.email}</p>}
          </>
        )}

        <label htmlFor="password">{t.form.password}</label>
        <SecretField
          words={t.form}
          id="password"
          name="password"
          maxLength={128}
          autoComplete={isNew ? "new-password" : "current-password"}
          aria-invalid={Boolean(fields.password)}
          aria-describedby={fields.password ? "password-problem" : isNew ? "password-hint" : undefined}
        />
        {fields.password ? (
          <p id="password-problem" className="problem">{fields.password}</p>
        ) : (
          isNew && <p id="password-hint" className="hint">{t.form.twelve}</p>
        )}
        {isNew && terms && <TermsBox language={language} />}
        <button type="submit" disabled={busy}>
          {busy ? words.busy : words.button}
        </button>
      </form>
      {!isNew && <Link href="/forgot" className="text-link">{t.signIn.forgot}</Link>}
      <p className="hint">
        {words.question} <Link href={isNew ? "/sign-in" : "/register"}>{words.link}</Link>
      </p>
    </div>
  );
}
