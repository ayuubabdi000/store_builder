"use client";

import { useId, useState, type FormEvent, type ReactNode } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError } from "@/lib/api";

type Props = {
  button: string;
  busyText: string;
  /** Returns what went wrong, if anything did. */
  send: (password: string, form: FormData) => Promise<ApiError | null>;
  cancel?: () => void;
  children?: ReactNode;
};

/** Asks for the password once more, before something important. */
export function PasswordForm({ button, busyText, send, cancel, children }: Props) {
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
      <label htmlFor={id}>Your password</label>
      <input id={id} name="password" type="password" required maxLength={128} autoComplete="current-password" />
      <div className="actions">
        <button type="submit" disabled={busy}>{busy ? busyText : button}</button>
        {cancel && <button type="button" className="quiet" onClick={cancel}>Cancel</button>}
      </div>
    </form>
  );
}
