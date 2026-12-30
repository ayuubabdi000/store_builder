"use client";

import { useId, useState, type FormEvent, type ReactNode } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError } from "@/lib/api";

type Props = {
  button: string;
  /** It takes something away. */
  danger?: boolean;
  /** The other words, if the page is not in English. */
  words?: { label: string; cancel: string; busy: string };
  /** Returns what went wrong, if anything did. */
  send: (password: string, form: FormData) => Promise<ApiError | null>;
  cancel?: () => void;
  children?: ReactNode;
};

const ENGLISH = { label: "Your password", cancel: "Cancel", busy: "One moment…" };

/** Asks for the password once more, before something important. */
export function PasswordForm({ button, danger, words = ENGLISH, send, cancel, children }: Props) {
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const id = useId();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError(null);
    const problem = await send(String(data.get("password")), data);
    setBusy(false);
    setError(problem);
    const field = form.elements.namedItem("password");
    if (field instanceof HTMLInputElement) {
      field.value = "";
      if (problem) field.focus();
    }
  }

  return (
    <form method="post" className="confirm" onSubmit={submit}>
      {error && <Notice error={error} />}
      {children}
      <label htmlFor={id}>{words.label}</label>
      <input id={id} name="password" type="password" required maxLength={128} autoComplete="current-password" />
      <div className="actions">
        <button type="submit" className={danger ? "danger" : undefined} disabled={busy}>{busy ? words.busy : button}</button>
        {cancel && <button type="button" className="quiet" onClick={cancel}>{words.cancel}</button>}
      </div>
    </form>
  );
}
