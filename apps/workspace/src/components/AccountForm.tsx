"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Logo } from "@/components/Logo";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type User } from "@/lib/api";
import { HOW } from "@/lib/texts";

const text = {
  "sign-in": {
    title: "Sign in",
    button: "Sign in",
    busy: "Signing in…",
    question: "New here?",
    link: "Create an account",
    href: "/register",
  },
  register: {
    title: "Create your account",
    button: "Create account",
    busy: "Creating account…",
    question: "Already have an account?",
    link: "Sign in",
    href: "/sign-in",
  },
} as const;

type Fields = { email?: string; password?: string };

function check(email: string, password: string, isNew: boolean): Fields {
  const problems: Fields = {};
  if (!/^\S+@\S+\.\S+$/.test(email)) problems.email = "Enter an email address, like name@example.com.";
  if (!password) problems.password = "Enter your password.";
  else if (isNew && password.length < 12) problems.password = "Use at least 12 characters.";
  return problems;
}

export function AccountForm({ mode }: { mode: keyof typeof text }) {
  const router = useRouter();
  const [fields, setFields] = useState<Fields>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const isNew = mode === "register";
  const words = text[mode];

  // Move to the first field that needs fixing, so keyboard and screen reader users find it.
  useEffect(() => {
    form.current?.querySelector<HTMLInputElement>("[aria-invalid=true]")?.focus();
  }, [fields]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email")).trim();
    const password = String(data.get("password"));
    const problems = check(email, password, isNew);
    setFields(problems);
    setError(null);
    if (problems.email || problems.password) return;

    setBusy(true);
    const result = await callApi<User>("POST", `/auth/${mode}`, { email, password });
    if (result.ok) {
      router.replace("/workspaces");
      router.refresh();
      return;
    }
    setBusy(false);
    if (result.error.fields) {
      setFields({
        email: result.error.fields.email && "Enter a valid email address.",
        password: result.error.fields.password && "Use between 12 and 128 characters.",
      });
    }
    setError(result.error);
  }

  return (
    <main className="split">
      <div className="glow welcome">
        <Link href="/" className="home-link">
          <Logo />
        </Link>
        <div className="welcome-text">
          <p className="welcome-title">Your idea, open for business</p>
          <p className="bubble" aria-hidden="true">A calm little shop for handmade ceramics…</p>
          <ol>
            {HOW.map(([title, what]) => (
              <li key={title}>
                <strong>{title}</strong>
                <span>{what}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>
      <div className="account">
        <h1>{words.title}</h1>
        <form ref={form} method="post" onSubmit={submit} noValidate>
          {error && <Notice error={error} />}
          <label htmlFor="email">Email</label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            aria-invalid={Boolean(fields.email)}
            aria-describedby={fields.email ? "email-problem" : undefined}
          />
          {fields.email && <p id="email-problem" className="problem">{fields.email}</p>}

          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            maxLength={128}
            autoComplete={isNew ? "new-password" : "current-password"}
            aria-invalid={Boolean(fields.password)}
            aria-describedby={fields.password ? "password-problem" : isNew ? "password-hint" : undefined}
          />
          {fields.password ? (
            <p id="password-problem" className="problem">{fields.password}</p>
          ) : (
            isNew && (
              <p id="password-hint" className="hint">
                At least 12 characters. Save it somewhere safe, because it cannot be reset yet.
              </p>
            )
          )}
          <button type="submit" disabled={busy}>
            {busy ? words.busy : words.button}
          </button>
        </form>
        <p className="hint">
          {words.question} <Link href={words.href}>{words.link}</Link>
        </p>
      </div>
    </main>
  );
}
