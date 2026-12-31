"use client";

import Link from "next/link";
import { useState } from "react";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, type DeleteNow as Now } from "@/lib/api";
import { date } from "@/lib/texts";

const WHY: Record<Now["closed"][number]["why"], string> = {
  no_mail: "Store Builder cannot send emails yet, and deleting at once needs one.",
  blocked: "This store is blocked. Nothing of it may disappear until that is decided.",
  reported: "Somebody has reported this store. That has to be decided first.",
  open_orders: "Real orders are still open. Finish or cancel them first, because these people may have paid.",
  not_confirmed: "Your email address is not confirmed yet.",
  address_silent: "Our emails do not reach you. Correct your address first.",
  address_new: "Your email address changed a few days ago. This protects you if somebody else did it.",
};

/** Asks for the email that confirms it. Nothing about the store changes here (013, FR-1212). */
export function DeleteNow({ path, now, cancel }: { path: string; now: Now; cancel: () => void }) {
  const [sent, setSent] = useState(false);
  if (now.closed.length > 0)
    return (
      <>
        <p>Not possible at the moment:</p>
        <ul>
          {now.closed.map((one) => (
            <li key={one.why}>
              {WHY[one.why]}
              {one.until && ` It is possible from ${date(one.until)} on.`}
              {one.orders.map((number) => (
                <span key={number}> <Link href={`${path}/orders/${number}`}>Order {number}</Link></span>
              ))}
              {["not_confirmed", "address_silent"].includes(one.why) && <> <Link href="/account">Open your account</Link></>}
            </li>
          ))}
        </ul>
        <p className="hint">“In 14 days” always works.</p>
        <div className="actions">
          <button type="button" className="quiet" onClick={cancel}>Cancel</button>
        </div>
      </>
    );
  if (sent)
    return (
      <p role="status" className="success">
        We sent you an email. Open the link in it to see what would be deleted, and press the last button there. It works for 60
        minutes. Nothing has changed until then.
      </p>
    );
  return (
    <PasswordForm
      button="Send me the email"
      danger
      cancel={cancel}
      send={async (password, form) => {
        const code = String(form.get("code") ?? "").trim();
        const body = { name: String(form.get("name")), password, ...(code && { code }) };
        const result = await callApi("POST", `${path}/deletion/now`, body);
        if (!result.ok) return result.error;
        setSent(true);
        return null;
      }}
    >
      <label htmlFor="now-name">
        Type the name of the store: <strong>{now.name}</strong>
      </label>
      <input id="now-name" name="name" required maxLength={200} autoComplete="off" />
      {now.code_needed && (
        <>
          <label htmlFor="now-code">Code from your app, or a spare code</label>
          <input id="now-code" name="code" required maxLength={20} autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} />
        </>
      )}
    </PasswordForm>
  );
}
