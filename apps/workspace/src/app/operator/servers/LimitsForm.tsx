"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { ask } from "@/lib/ask";
import { callApi, type ApiError } from "@/lib/api";
import { money } from "@/lib/money";
import { readLimits, type Limits, type TypedSize } from "@/lib/servers";

const FIELDS = [
  ["share", "Share of each plan payment that may pay for servers, in percent", "1 to 100. It counts for payments from now on. While it is empty, no payment counts for servers."],
  ["tax", "Tax on a server, in percent", "0 to 50. It is added to the provider’s price."],
  ["highest_price", "At most for one server in a month, in dollars", "With tax, like 24.99."],
  ["highest_month", "At most for all servers in one calendar month, in dollars", "With tax, new servers and renewals together."],
  ["most_places", "At most how many stores on one server", "1 to 50. A smaller server gets fewer. One with 8 GB has room for 6."],
  ["grace_days", "How many days stores stay online after a plan has ended", "0 to 60. It also moves the day for plans that have ended already. Owners get an email 7 days and 1 day before."],
] as const;
const SIZE = [
  ["item_id", "Name of the server’s size and price"],
  ["data_center_id", "Number of the place"],
  ["template_id", "Number of the system"],
] as const;
const NOTHING: TypedSize = { item_id: "", data_center_id: "", template_id: "" };

/** What the operator allows. A field that is empty is not decided, and nothing is suggested in its place. */
export function LimitsForm({ limits, on }: { limits: Limits; on: boolean }) {
  const router = useRouter();
  const id = useId();
  const [sizes, setSizes] = useState<TypedSize[]>(() =>
    (limits.allowed ?? []).map((one) => ({ item_id: one.item_id, data_center_id: String(one.data_center_id), template_id: String(one.template_id) })),
  );
  const [error, setError] = useState<ApiError | null>(null);
  const [state, setState] = useState<"" | "busy" | "saved">("");
  const saved = {
    share: String(limits.share ?? ""),
    tax: String(limits.tax ?? ""),
    highest_price: limits.highest_price === null ? "" : money(limits.highest_price),
    highest_month: limits.highest_month === null ? "" : money(limits.highest_month),
    most_places: String(limits.most_places ?? ""),
    grace_days: String(limits.grace_days),
  };

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "");
    const typed = { share: text("share"), tax: text("tax"), highest_price: text("highest_price"), highest_month: text("highest_month"), most_places: text("most_places"), grace_days: text("grace_days") };
    const body = readLimits(typed, sizes);
    if (typeof body === "string") {
      setState("");
      return setError({ code: "invalid_input", message: "Nothing was saved.", next_action: body, work_saved: false });
    }
    const missing = Object.values(body).some((value) => value === null);
    if (on && missing && !(await ask("One decision would be missing, so buying is switched off. Is that right?"))) return;
    setState("busy");
    const result = await callApi("PUT", "/operator/servers/limits", body);
    setError(result.ok ? null : result.error);
    setState(result.ok ? "saved" : "");
    if (result.ok) router.refresh();
  }

  return (
    <form className="confirm" onSubmit={save} onChange={() => setState("")}>
      {error && <Notice error={error} />}
      {FIELDS.map(([name, label, hint]) => (
        <div key={name}>
          <label htmlFor={`${id}-${name}`}>{label}</label>
          <input id={`${id}-${name}`} name={name} inputMode="decimal" autoComplete="off" placeholder="Not decided" defaultValue={saved[name]} aria-describedby={`${id}-${name}-hint`} />
          <p id={`${id}-${name}-hint`} className="hint">{hint}</p>
        </div>
      ))}
      <h3>Servers that may be bought</h3>
      <p className="hint">Only what is on this list. The name and the numbers are the ones that Hostinger uses. While the list is empty, nothing can be bought.</p>
      {sizes.map((one, index) => (
        <fieldset key={index}>
          <legend>Allowed server {index + 1}</legend>
          {SIZE.map(([name, label]) => (
            <div key={name}>
              <label htmlFor={`${id}-${name}-${index}`}>{label}</label>
              <input
                id={`${id}-${name}-${index}`}
                value={one[name]}
                inputMode={name === "item_id" ? undefined : "numeric"}
                autoComplete="off"
                onChange={(event) => setSizes(sizes.map((old, at) => (at === index ? { ...old, [name]: event.target.value } : old)))}
              />
            </div>
          ))}
          <button type="button" className="quiet" onClick={() => { setSizes(sizes.filter((_, at) => at !== index)); setState(""); }}>Take it off the list</button>
        </fieldset>
      ))}
      <div className="actions">
        <button type="submit" disabled={state === "busy"}>{state === "busy" ? "One moment…" : "Save my limits"}</button>
        {sizes.length < 20 && <button type="button" className="quiet" onClick={() => { setSizes([...sizes, NOTHING]); setState(""); }}>Allow a server</button>}
      </div>
      <p role="status" className="hint">{state === "saved" && "Saved."}</p>
    </form>
  );
}
