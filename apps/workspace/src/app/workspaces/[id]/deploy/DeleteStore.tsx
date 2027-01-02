"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, type ApiError, type DeleteNow as Now } from "@/lib/api";
import { date } from "@/lib/texts";
import { DeleteNow } from "./DeleteNow";

type Props = { path: string; name: string; deleteAt: string | null; /** Whether it can also go at once. */ now: Now | null };

/** Deleting a store, with 14 days to change one's mind, or at once with an email (013). */
export function DeleteStore({ path, name, deleteAt, now }: Props) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [when, setWhen] = useState<"later" | "now">("later");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function keep() {
    setBusy(true);
    const result = await callApi("DELETE", `${path}/deletion`);
    setBusy(false);
    if (!result.ok) return setError(result.error);
    setAsking(false);
    router.refresh();
  }

  if (deleteAt)
    return (
      <section className="card" aria-labelledby="deleting">
        <h2 id="deleting">This store will be deleted on {date(deleteAt)}</h2>
        {error && <Notice error={error} />}
        <p>
          Shoppers cannot open it any more. You can still look at everything, but nothing can be changed. Until
          then you can change your mind.
        </p>
        <div className="actions">
          <button type="button" disabled={busy} onClick={keep}>Keep my store</button>
          {now && !asking && <button type="button" className="quiet danger" onClick={() => setAsking(true)}>Delete it now, for good…</button>}
        </div>
        {now && asking && <DeleteNow path={path} now={now} cancel={() => setAsking(false)} />}
      </section>
    );

  return (
    <section className="card" aria-labelledby="delete">
      <h2 id="delete">Delete this store</h2>
      <p>
        It goes offline, and its texts, products, pictures, orders, and receipts are deleted for good.
      </p>
      <p>
        <strong>Did you have real orders?</strong> Then first download your <Link href={`${path}/receipts`}>receipts</Link>. You may have to keep them for
        years.
      </p>
      {asking && now && (
        <fieldset>
          <legend>When?</legend>
          <label className="pick">
            <input type="radio" name="when" checked={when === "later"} onChange={() => setWhen("later")} />
            In 14 days. Shoppers cannot open it any more, and you can still change your mind.
          </label>
          <label className="pick">
            <input type="radio" name="when" checked={when === "now"} onChange={() => setWhen("now")} />
            Now, for good. We send you an email to confirm it. After that, nobody can bring it back.
          </label>
        </fieldset>
      )}
      {asking && now && when === "now" ? (
        <DeleteNow path={path} now={now} cancel={() => setAsking(false)} />
      ) : asking ? (
        <PasswordForm
          button="Delete this store"
          danger
          cancel={() => setAsking(false)}
          send={async (password, form) => {
            const body = { name: String(form.get("name")), password };
            const result = await callApi("POST", `${path}/deletion`, body);
            if (!result.ok) return result.error;
            router.refresh();
            return null;
          }}
        >
          <label htmlFor="name">
            Type the name of the store: <strong>{name}</strong>
          </label>
          <input id="name" name="name" required maxLength={200} autoComplete="off" autoFocus />
        </PasswordForm>
      ) : (
        <div className="actions">
          <button type="button" className="quiet danger" onClick={() => setAsking(true)}>Delete this store…</button>
        </div>
      )}
    </section>
  );
}
