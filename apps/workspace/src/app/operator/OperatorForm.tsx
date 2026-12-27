"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

export type Field = {
  name: string;
  label: string;
  type?: "text" | "email" | "number" | "long";
  hint?: string;
  value?: string | number;
  optional?: boolean;
  least?: number;
  options?: [value: string, label: string][];
};

type Props = {
  method?: "POST" | "PUT" | "DELETE";
  path: string;
  fields?: Field[];
  /** Sent together with the fields. */
  more?: Record<string, unknown>;
  /** The fields are numbers inside this name. */
  inside?: string;
  button: string;
  quiet?: boolean;
  /** Asked before sending. */
  sure?: string;
};

/** One form for everything that the operator does. The page loads again afterwards. */
export function OperatorForm({ method = "POST", path, fields = [], more, inside, button, quiet, sure }: Props) {
  const router = useRouter();
  const id = useId();
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState("");

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sure && !window.confirm(sure)) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const given: Record<string, unknown> = {};
    for (const { name, type } of fields) {
      const value = String(data.get(name) ?? "").trim();
      if (type === "number") {
        if (value !== "") given[name] = Number(value);
      } else given[name] = value;
    }
    const body = { ...(inside ? { [inside]: given } : given), ...more };
    setBusy(true);
    setError(null);
    const result = await callApi<{ link?: string } | undefined>(
      method,
      `/operator${path}`,
      method === "DELETE" ? undefined : body,
    );
    setBusy(false);
    if (!result.ok) return setError(result.error);
    setLink(result.data?.link ?? "");
    if (!inside) form.reset();
    router.refresh();
  }

  return (
    <form className="confirm" method="post" onSubmit={send}>
      {error && <Notice error={error} />}
      {fields.map(({ name, label, type = "text", hint, value, optional, least, options }) => {
        const common = { id: `${id}-${name}`, name, required: !optional, "aria-describedby": hint ? `${id}-${name}-hint` : undefined };
        return (
          <div key={name}>
            <label htmlFor={common.id}>{label}</label>
            {options ? (
              <select {...common}>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
            ) : type === "long" ? (
              <textarea {...common} rows={3} minLength={least} maxLength={500} defaultValue={value} />
            ) : (
              <input {...common} type={type} min={type === "number" ? 0 : undefined} minLength={type === "number" ? undefined : least} defaultValue={value} autoComplete="off" />
            )}
            {hint && <p id={`${common.id}-hint`} className="hint">{hint}</p>}
          </div>
        );
      })}
      <div className="actions">
        <button type="submit" className={quiet ? "quiet" : undefined} disabled={busy}>{busy ? "One moment…" : button}</button>
      </div>
      {link && (
        <p className="success" role="status">
          Copy this link now. It is shown only once: <strong className="address">{link}</strong>
        </p>
      )}
    </form>
  );
}
