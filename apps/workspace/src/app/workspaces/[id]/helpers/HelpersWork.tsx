"use client";

import { ask } from "@/lib/ask";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, type ApiError, type Helper, type Helpers } from "@/lib/api";
import { date } from "@/lib/texts";
import { fromMoment } from "../TimeFields";

const does = (one: { orders: boolean; products: boolean }) =>
  one.orders && one.products ? "Orders, products, and stock" : one.orders ? "Orders" : "Products and stock";

function Parts({ id, first }: { id: string; first?: Helper }) {
  return (
    <>
      <label className="check"><input type="checkbox" name="orders" defaultChecked={first?.orders ?? true} aria-describedby={`${id}-orders`} /> Orders</label>
      <p id={`${id}-orders`} className="hint">Leads orders, answers requests for help, confirms money, and sees names, numbers, and addresses of shoppers.</p>
      <label className="check"><input type="checkbox" name="products" defaultChecked={first?.products ?? false} aria-describedby={`${id}-products`} /> Products and stock</label>
      <p id={`${id}-products`} className="hint">Changes products, prices, pictures of products, and pieces. Shoppers see that at once.</p>
    </>
  );
}

const partsOf = (data: FormData) => ({ orders: data.get("orders") === "on", products: data.get("products") === "on" });
const NOTHING = "Choose at least one thing that this person may do.";

/** Invites people, changes what they may do, and removes them. */
export function HelpersWork({ path, first }: { path: string; first: Helpers }) {
  const [seen, setSeen] = useState(first);
  const [open, setOpen] = useState<string | null>(null); // a helper's ID, or "new"
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(method: string, target: string, body?: unknown) {
    setBusy(true);
    const result = await callApi<Helpers>(method, `${path}/helpers${target}`, body);
    setBusy(false);
    setError(result.ok ? null : result.error);
    if (result.ok) {
      setSeen(result.data);
      setOpen(null);
    }
  }

  function change(event: FormEvent<HTMLFormElement>, one: Helper) {
    event.preventDefault();
    const parts = partsOf(new FormData(event.currentTarget));
    if (!parts.orders && !parts.products) return setError(fromMoment(NOTHING));
    void send("PUT", `/${one.id}`, parts);
  }

  return (
    <>
      {seen.link && (
        <section className="card ask" aria-labelledby="link-title">
          <h2 id="link-title">Send this link to your helper</h2>
          <p>Copy it now, because it is shown only once. It works once, for 7 days, and only for this person.</p>
          <p className="address"><strong>{seen.link}</strong></p>
        </section>
      )}
      {error && <Notice error={error} />}
      {seen.helpers.length > 0 && (
        <section className="card" aria-labelledby="now">
          <h2 id="now">Your helpers</h2>
          <ul className="plain-list">
            {seen.helpers.map((one) => (
              <li key={one.id}>
                <strong className="address">
                  {one.email} <span className={one.state === "works" ? "tag good" : "tag"}>{one.state === "works" ? "Works here" : "Invited"}</span>
                </strong>
                <span>{does(one)}</span>
                {one.expires_at && <span className="hint" suppressHydrationWarning>The invitation works until {date(one.expires_at)}.</span>}
                {open === one.id ? (
                  <form className="confirm" onSubmit={(event) => change(event, one)}>
                    <Parts id={one.id} first={one} />
                    <div className="actions">
                      <button type="submit" disabled={busy}>Save</button>
                      <button type="button" className="quiet" onClick={() => setOpen(null)}>Cancel</button>
                    </div>
                  </form>
                ) : (
                  <span className="actions">
                    <button type="button" className="quiet" disabled={busy} onClick={() => setOpen(one.id)}>
                      Change<span className="hidden-label"> what {one.email} may do</span>
                    </button>
                    <button
                      type="button"
                      className="quiet"
                      disabled={busy}
                      onClick={async () => {
                        if (await ask(`Remove ${one.email}? They have no access from this moment.`, "Yes, remove", "No", true)) void send("DELETE", `/${one.id}`);
                      }}
                    >
                      Remove<span className="hidden-label"> {one.email}</span>
                    </button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="card" aria-labelledby="invite">
        <h2 id="invite">Invite somebody</h2>
        {open === "new" ? (
          <PasswordForm
            button="Make an invitation"
            cancel={() => setOpen(null)}
            send={async (password, form) => {
              const parts = partsOf(form);
              if (!parts.orders && !parts.products) return fromMoment(NOTHING);
              const result = await callApi<Helpers>("POST", `${path}/helpers`, { ...parts, password, email: String(form.get("email")).trim() });
              if (!result.ok) return result.error.fields?.email ? fromMoment("Enter an email address, like name@example.com.") : result.error;
              setError(null);
              setSeen(result.data);
              setOpen(null);
              return null;
            }}
          >
            <label htmlFor="helper-email">Email address of the person</label>
            <input id="helper-email" name="email" type="email" required maxLength={254} autoComplete="off" autoFocus />
            <Parts id="new" />
          </PasswordForm>
        ) : seen.helpers.length >= seen.most ? (
          <p>You have {seen.most} helpers. Remove somebody first.</p>
        ) : (
          <div className="actions"><button type="button" onClick={() => setOpen("new")}>Invite somebody…</button></div>
        )}
      </section>
    </>
  );
}
