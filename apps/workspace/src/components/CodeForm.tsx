"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type User } from "@/lib/api";
import { explain, textsFor, type Language } from "@/lib/language";

type Props = { ticket: string; language: Language; done: () => void; again: () => void };

/** The second step: the password was right, and a code is missing. */
export function CodeForm({ ticket, language, done, again }: Props) {
  const all = textsFor(language);
  const t = all.second;
  const field = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => field.current?.focus(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = field.current?.value.trim() ?? "";
    if (!code) return field.current?.focus();
    setBusy(true);
    setError(null);
    const result = await callApi<User>("POST", "/auth/second", { ticket, code });
    if (result.ok) return done();
    setBusy(false);
    setError(explain(all, result.error));
    if (field.current) {
      field.current.value = "";
      field.current.focus();
    }
  }

  return (
    <div className="account">
      <h1>{t.askTitle}</h1>
      <form method="post" onSubmit={submit} noValidate>
        {error && <Notice error={error} />}
        <label htmlFor="code">{t.code}</label>
        <input ref={field} id="code" name="code" type="text" maxLength={20} autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} aria-describedby="code-hint" />
        <p id="code-hint" className="hint">{t.askHint}</p>
        <button type="submit" disabled={busy}>{busy ? all.signIn.busy : all.signIn.button}</button>
      </form>
      <div className="actions"><button type="button" className="quiet" onClick={again}>{t.back}</button></div>
      <p className="hint">{t.lost}</p>
    </div>
  );
}
