"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { ask } from "@/lib/ask";
import { callApi, type ApiError } from "@/lib/api";
import { micro, minor } from "@/lib/money";

export type Field = {
  name: string;
  label: string;
  type?: "text" | "email" | "number" | "long" | "money" | "dollars" | "whole" | "date"; // money is typed as 9.99, and sent as 999. Dollars become millionths. "whole" can be less than 0.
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
  /** It takes something away from somebody. */
  danger?: boolean;
  /** Asked before sending. */
  sure?: string;
};

const NO_PRICE: ApiError = {
  code: "invalid_input",
  message: "That is no price.",
  next_action: "Type it like 9.99.",
  work_saved: false,
};

const NO_NUMBER: ApiError = { ...NO_PRICE, message: "That is no number of credits.", next_action: "Type a whole number, like 50 or −50." };
const NO_DOLLARS: ApiError = { ...NO_PRICE, next_action: "Type dollars, like 0.15, with at most six digits after the point." };

/** One form for everything that the operator does. The page loads again afterwards. */
export function OperatorForm({ method = "POST", path, fields = [], more, inside, button, quiet, danger, sure }: Props) {
  const router = useRouter();
  const id = useId();
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState("");

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget; // before the question, because the event ends there
    if (sure && !(await ask(sure, "Yes", "No", danger))) return;
    const data = new FormData(form);
    const given: Record<string, unknown> = {};
    for (const { name, type } of fields) {
      const value = String(data.get(name) ?? "").trim();
      if (type === "number") {
        if (value !== "") given[name] = Number(value);
      } else if (type === "whole") {
        const amount = Number(value.replace("−", "-"));
        if (!Number.isInteger(amount) || amount === 0) return setError(NO_NUMBER);
        given[name] = amount;
      } else if (type === "money" || type === "dollars") {
        const amount = type === "money" ? minor(value) : micro(value);
        if (Number.isNaN(amount)) return setError(type === "money" ? NO_PRICE : NO_DOLLARS);
        given[name] = amount;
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
              <select {...common} defaultValue={value}>{options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
            ) : type === "long" ? (
              <textarea {...common} rows={3} minLength={least} maxLength={500} defaultValue={value} />
            ) : (
              <input {...common} type={["money", "dollars", "whole"].includes(type) ? "text" : type} inputMode={type === "money" || type === "dollars" ? "decimal" : undefined} min={type === "number" ? 0 : undefined} minLength={type === "number" ? undefined : least} defaultValue={value} autoComplete="off" />
            )}
            {hint && <p id={`${common.id}-hint`} className="hint">{hint}</p>}
          </div>
        );
      })}
      <div className="actions">
        <button type="submit" className={danger ? "danger" : quiet ? "quiet" : undefined} disabled={busy}>{busy ? "One moment…" : button}</button>
      </div>
      {link && (
        <p className="success" role="status">
          Copy this link now. It is shown only once: <strong className="address">{link}</strong>
        </p>
      )}
    </form>
  );
}
