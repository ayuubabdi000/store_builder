"use client";

import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type PayMethod, type Selling } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";

type Draft = Omit<PayMethod, "highest_minor"> & { key: number; highest: string };
type Wrong = Record<string, string>;

const NAMES = { mobile: "Mobile money", bank: "Bank transfer", cash: "Cash on delivery" };
const MOST = 10;

/** How shoppers pay the owner. Every change needs the password. */
export function Methods({ path, selling }: { path: string; selling: Selling }) {
  const router = useRouter();
  const { suggested } = selling;
  const next = useRef(0);
  const [drafts, setDrafts] = useState<Draft[] | null>(null);
  const [wrong, setWrong] = useState<Wrong>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  const draft = ({ highest_minor, ...one }: PayMethod): Draft => ({ ...one, key: next.current++, highest: highest_minor === null ? "" : money(highest_minor) });
  /** Begins with what the owner has said already: the name typed above, or saved before. */
  const begin = (kind: PayMethod["kind"], above: Draft[]) => {
    const number = kind === "mobile" && above.every((one) => one.kind !== "mobile") ? suggested.number : null;
    const name = kind === "cash" ? null : above.find((one) => one.name.trim())?.name ?? suggested.receiver;
    return draft({ id: null, kind, service: "", number: number ?? "", name: name ?? "", highest_minor: null, on: true });
  };
  const add = (kind: PayMethod["kind"]) => setDrafts([...(drafts ?? []), begin(kind, drafts ?? [])]);
  const change = (key: number, fields: Partial<Draft>) => setDrafts(drafts!.map((one) => (one.key === key ? { ...one, ...fields } : one)));

  /** Somebody corrects it, so the message goes. */
  const right = (name: string) => wrong[name] && setWrong({ ...wrong, [name]: "" });

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const found: Wrong = {};
    const methods = drafts!.map(({ key, highest, ...one }) => {
      if (one.kind === "cash") {
        const most = highest.trim() === "" ? null : minor(highest);
        if (Number.isNaN(most)) found[`${key}-highest`] = "Write an amount, like 50.";
        return { id: one.id, kind: one.kind, on: one.on, highest_minor: most };
      }
      if (!one.service.trim()) found[`${key}-service`] = "Write the name that shoppers know, like EVC Plus.";
      if (one.number.trim().length < 4) found[`${key}-number`] = "Write the number that receives the money.";
      if (one.name.trim().length < 2) found[`${key}-name`] = "Write the name that shoppers see when they pay.";
      return one;
    });
    const password = String(new FormData(event.currentTarget).get("password"));
    if (!password) found.password = "Type your password.";
    setWrong(found);
    const [first] = Object.keys(found);
    if (first) return form.current?.querySelector<HTMLElement>(`[id="pay-${first}"]`)?.focus();
    setBusy(true);
    setError(null);
    const result = await callApi("PUT", `${path}/selling/methods`, { methods, password, revision: selling.revision });
    setBusy(false);
    if (!result.ok) return setError(result.error);
    setDrafts(null);
    router.refresh();
  }

  const field = (one: Draft, name: "service" | "number" | "name" | "highest", label: string, hint: string, most: number) => {
    const id = `pay-${one.key}-${name}`;
    const problem = wrong[`${one.key}-${name}`];
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <input
          id={id}
          type="text"
          inputMode={name === "highest" ? "decimal" : undefined}
          value={one[name]}
          maxLength={most}
          autoComplete="off"
          aria-invalid={Boolean(problem)}
          aria-describedby={`${id}-hint`}
          onChange={(event) => (change(one.key, { [name]: event.target.value }), right(`${one.key}-${name}`))}
        />
        <p id={`${id}-hint`} className={problem ? "problem" : "hint"}>{problem || hint}</p>
      </div>
    );
  };

  if (!drafts)
    return (
      <section className="card" aria-labelledby="methods">
        <h2 id="methods">How shoppers pay you</h2>
        {selling.methods.length === 0 && <p>Nothing yet. Add your mobile money number, your bank, or cash on delivery.</p>}
        {selling.methods.length > 0 && <ul className="plain-list">
          {selling.methods.map((one) => (
            <li key={one.id}>
              <span className="named">
                <strong>{one.kind === "cash" ? NAMES.cash : one.service}</strong>
                <span className={one.on ? "tag good" : "tag"}>{one.on ? "On" : "Off"}</span>
              </span>
              <span>
                {one.kind !== "cash"
                  ? `${one.number}, ${one.name}`
                  : one.highest_minor
                    ? `Up to ${priced(one.highest_minor, selling.currency)}`
                    : "For every order"}
              </span>
            </li>
          ))}
        </ul>}
        <div className="actions">
          <button type="button" className="quiet" onClick={() => setDrafts(selling.methods.length > 0 ? selling.methods.map(draft) : [begin("mobile", [])])}>
            {selling.methods.length > 0 ? "Change how shoppers pay…" : "Add a way to pay…"}
          </button>
        </div>
      </section>
    );
  return (
    <section className="card" aria-labelledby="methods">
      <h2 id="methods">How shoppers pay you</h2>
      <form ref={form} className="selling" method="post" onSubmit={save} noValidate>
        {error && <Notice error={error} />}
        {drafts.map((one) => (
          <fieldset key={one.key} className="part">
            <legend>{NAMES[one.kind]}</legend>
            {one.kind === "cash" ? (
              field(one, "highest", `The most that you want to carry (${selling.currency}, only if you want)`, "Larger orders cannot be paid in cash. Leave it empty for every order.", 10)
            ) : (
              <>
                {field(one, "service", one.kind === "bank" ? "Name of the bank" : "Name of the service", one.kind === "bank" ? "As your customers call it." : "Such as EVC Plus, Zaad, or Sahal.", 60)}
                {field(one, "number", one.kind === "bank" ? "Account number" : "Number that receives the money", one.id === null && one.kind === "mobile" && one.number !== "" && one.number === suggested.number
                  ? "Filled in from what you told us before. Is it the number that receives the money?"
                  : "Check it twice. Shoppers send their money there.", 40)}
                {field(one, "name", "Name of the receiver", "The name that shoppers see when they pay.", 80)}
              </>
            )}
            <div className="actions">
              <label className="check">
                <input type="checkbox" checked={one.on} onChange={(event) => change(one.key, { on: event.target.checked })} />
                Shoppers can use it
              </label>
              <button type="button" className="quiet" onClick={() => setDrafts(drafts.filter((other) => other !== one))}>
                Remove<span className="hidden-label"> {one.service || NAMES[one.kind]}</span>
              </button>
            </div>
          </fieldset>
        ))}
        {drafts.length === 0 && <p>There is no way to pay now.</p>}
        <div className="actions">
          {drafts.length < MOST && (
            <>
              <button type="button" className="quiet" onClick={() => add("mobile")}>Add mobile money</button>
              <button type="button" className="quiet" onClick={() => add("bank")}>Add a bank</button>
              {drafts.every((one) => one.kind !== "cash") && <button type="button" className="quiet" onClick={() => add("cash")}>Add cash on delivery</button>}
            </>
          )}
        </div>
        <div className="field">
          <label htmlFor="pay-password">Your password</label>
          <input id="pay-password" name="password" type="password" autoComplete="current-password" maxLength={128} aria-invalid={Boolean(wrong.password)} aria-describedby="pay-password-hint" onChange={() => right("password")} />
          <p id="pay-password-hint" className={wrong.password ? "problem" : "hint"}>
            {wrong.password || "So that nobody else can change where the money goes. You also get a message about it."}
          </p>
        </div>
        <div className="actions">
          <button type="submit" disabled={busy}>{busy ? "One moment…" : "Save how shoppers pay"}</button>
          <button type="button" className="quiet" onClick={() => (setDrafts(null), setWrong({}), setError(null))}>Cancel</button>
        </div>
      </form>
    </section>
  );
}
