"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";
import { explain, textsFor, type Language } from "@/lib/language";
import { changes, LEGAL_VERSION } from "@/texts/legal";

/** The box that a new owner ticks, with links to both texts. */
export function TermsBox({ language }: { language: Language }) {
  const t = textsFor(language).legal;
  return (
    <div className="check">
      <input id="adult" name="adult" type="checkbox" required />
      <label htmlFor="adult">{t.agree}</label>
      <p>
        <a href="/terms" target="_blank">{t.terms}</a> · <a href="/privacy" target="_blank">{t.privacy}</a>
      </p>
    </div>
  );
}

/** For owners who have not agreed to the present terms yet. They can look at everything meanwhile. */
export function AgreeTerms({ language }: { language: Language }) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.legal;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function agree(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    const result = await callApi("POST", "/account/terms", { version: LEGAL_VERSION, adult: true });
    setBusy(false);
    if (result.ok) router.refresh();
    else setError(explain(all, result.error));
  }

  return (
    <section className="card agree" aria-labelledby="agree-title" lang={language}>
      <h2 id="agree-title">{t.neededTitle}</h2>
      <p>{t.needed}</p>
      <p><strong>{t.whatIsNew}</strong> {changes[language]}</p>
      <form className="confirm" method="post" onSubmit={agree}>
        {error && <Notice error={error} />}
        <TermsBox language={language} />
        <div className="actions">
          <button type="submit" disabled={busy}>{busy ? all.form.busy : t.agreeButton}</button>
        </div>
      </form>
    </section>
  );
}
