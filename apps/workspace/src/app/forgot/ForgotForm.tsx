"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { explain, textsFor, type Language } from "@/lib/language";

/** Asks for a link. The answer is the same, whether there is an account or not. */
export function ForgotForm({ language, mail }: { language: Language; mail: boolean }) {
  const all = textsFor(language);
  const t = all.forgot;
  const [state, setState] = useState<"ready" | "busy" | "sent">("ready");
  const [wrong, setWrong] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const sent = state === "sent";

  useEffect(() => {
    if (sent) title.current?.focus();
  }, [sent]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const field = event.currentTarget.elements.namedItem("email") as HTMLInputElement;
    const email = field.value.trim();
    const bad = !/^\S+@\S+\.\S+$/.test(email);
    setWrong(bad);
    setError(null);
    if (bad) return field.focus();
    setState("busy");
    const result = await callApi("POST", "/auth/forgot", { email });
    setState(result.ok ? "sent" : "ready");
    if (result.ok) return;
    if (result.error.fields) setWrong(true);
    else setError(explain(all, result.error));
  }

  return (
    <div className="account">
      <h1 ref={title} tabIndex={-1}>{sent ? t.sentTitle : t.title}</h1>
      {sent ? (
        <p>{t.sent}</p>
      ) : !mail ? (
        <p>{t.off}</p>
      ) : (
        <>
          <p>{t.text}</p>
          <form method="post" onSubmit={submit} noValidate>
            {error && <Notice error={error} />}
            <label htmlFor="email">{all.form.email}</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              aria-invalid={wrong}
              aria-describedby={wrong ? "email-problem" : undefined}
            />
            {wrong && <p id="email-problem" className="problem">{all.form.wrongEmail}</p>}
            <button type="submit" disabled={state === "busy"}>{state === "busy" ? all.form.busy : t.button}</button>
          </form>
        </>
      )}
      <Link href="/sign-in" className="text-link">{t.back}</Link>
    </div>
  );
}
