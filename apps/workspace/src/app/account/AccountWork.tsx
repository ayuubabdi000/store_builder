"use client";

import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { ConfirmAddress } from "@/components/ConfirmAddress";
import { Notice } from "@/components/Notice";
import { Use } from "@/components/Use";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, saveFile, type Account, type ApiError } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";

type Part = "email" | "password" | "download" | "delete";
type Props = { account: Account; language: Language; deleteDay: string | null; secondStep: boolean; creditsOn: boolean; safety: ReactNode };

/** Signing in, taking one's data along, and leaving. */
export function AccountWork({ account, language, deleteDay, secondStep, creditsOn, safety }: Props) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.account;
  const [open, setOpen] = useState<Part | null>(null);
  const [done, setDone] = useState<{ part: Part; text: string } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  /** One button that needs no password. */
  async function press(method: string, path: string, then: () => void) {
    setBusy(true);
    setError(null);
    const result = await callApi(method, path);
    setBusy(false);
    if (result.ok) then();
    else setError(explain(all, result.error));
  }

  /** A button that opens a form, and what became of it. */
  function part(name: Part, ask: string, form: (cancel: () => void) => ReactNode, danger = false) {
    return (
      <>
        {done?.part === name && <p className="success" role="status">{done.text}</p>}
        {open === name ? (
          form(() => setOpen(null))
        ) : (
          <div className="actions">
            <button type="button" className={danger ? "quiet danger" : "quiet"} onClick={() => { setOpen(name); setDone(null); }}>{ask}</button>
          </div>
        )}
      </>
    );
  }

  const finish = (name: Part, text: string) => {
    setDone({ part: name, text });
    setOpen(null);
    return null;
  };
  const words = { label: all.form.yourPassword, cancel: all.form.cancel, busy: all.form.busy };
  const said = (problem: ApiError) => explain(all, problem);

  return (
    <>
      {deleteDay && (
        <section className="card" aria-labelledby="deleting">
          <h2 id="deleting">{fill(t.deletingTitle, { date: deleteDay })}</h2>
          <p>{t.deletingText}</p>
          <div className="actions">
            <button type="button" disabled={busy} onClick={() => press("DELETE", "/account/deletion", () => router.refresh())}>
              {t.keep}
            </button>
          </div>
        </section>
      )}
      {error && <Notice error={error} />}

      <section className="card" aria-labelledby="email-title">
        <h2 id="email-title">
          {t.emailTitle}{" "}
          <span className={account.confirmed ? "tag good" : "tag warn"}>
            {account.confirmed ? t.confirmed : t.notConfirmed}
          </span>
        </h2>
        <p><strong className="address">{account.email}</strong></p>
        {account.silent && (
          <div className="notice">
            <p>{t.silent}</p>
            <div className="actions">
              <button type="button" className="quiet" disabled={busy} onClick={() => press("POST", "/account/address-works", () => router.refresh())}>{t.silentWorks}</button>
            </div>
          </div>
        )}
        {!account.confirmed && <ConfirmAddress language={language} mail={account.mail} creditsOn={creditsOn} />}
        {account.mail &&
          part("email", t.changeEmail, (cancel) => (
            <PasswordForm
              button={t.changeEmailButton}
              words={words}
              cancel={cancel}
              send={async (password, form) => {
                const email = String(form.get("email")).trim();
                const result = await callApi("POST", "/account/email", { email, password, ...(secondStep && { code: String(form.get("code")) }) });
                if (result.ok) return finish("email", fill(t.emailAsked, { email }));
                return result.error.fields
                  ? { ...result.error, message: all.form.wrongEmail, next_action: "" }
                  : said(result.error);
              }}
            >
              <label htmlFor="new-email">{t.newEmail}</label>
              <input id="new-email" name="email" type="email" required maxLength={254} autoComplete="email" autoFocus />
              {secondStep && (
                <>
                  <label htmlFor="email-code">{all.second.code}</label>
                  <input id="email-code" name="code" type="text" required maxLength={20} autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} />
                </>
              )}
            </PasswordForm>
          ))}
      </section>

      <Use use={account.use} language={language} />

      <section className="card" aria-labelledby="password-title">
        <h2 id="password-title">{t.passwordTitle}</h2>
        <p>{t.passwordText}</p>
        {part("password", t.changePassword, (cancel) => (
          <PasswordForm
            button={t.changePasswordButton}
            words={{ ...words, label: all.form.presentPassword }}
            cancel={cancel}
            send={async (password, form) => {
              const result = await callApi("POST", "/account/password", { password, new: String(form.get("new")) });
              if (result.ok) return finish("password", t.passwordChanged);
              return result.error.fields
                ? { ...result.error, message: all.form.wrongLength, next_action: "" }
                : said(result.error);
            }}
          >
            <label htmlFor="new-password">{all.form.newPassword}</label>
            <input
              id="new-password"
              name="new"
              type="password"
              required
              minLength={12}
              maxLength={128}
              autoComplete="new-password"
              aria-describedby="new-hint"
              autoFocus
            />
            <p id="new-hint" className="hint">{all.form.twelve}</p>
          </PasswordForm>
        ))}
      </section>

      {safety}

      <section className="card" aria-labelledby="devices">
        <h2 id="devices">{t.devicesTitle}</h2>
        <p>{t.devicesText}</p>
        <div className="actions">
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() =>
              press("POST", "/auth/sign-out-everywhere", () => {
                router.replace("/sign-in");
                router.refresh();
              })
            }
          >
            {t.everywhere}
          </button>
        </div>
      </section>

      <section className="card" aria-labelledby="data">
        <h2 id="data">{t.dataTitle}</h2>
        <p>{t.dataText}</p>
        {part("download", t.download, (cancel) => (
          <PasswordForm
            button={t.downloadButton}
            words={{ ...words, busy: t.collecting }}
            cancel={cancel}
            send={async (password) => {
              const problem = await saveFile("/account/download", { password }, "store-builder-data.zip");
              return problem ? said(problem) : finish("download", t.ready);
            }}
          />
        ))}
      </section>

      {!deleteDay && (
        <section className="card" aria-labelledby="delete">
          <h2 id="delete">{t.deleteTitle}</h2>
          <p>{t.deleteText}</p>
          {part("delete", t.delete, (cancel) => (
            <PasswordForm
              button={t.deleteButton}
              danger
              words={words}
              cancel={cancel}
              send={async (password) => {
                const result = await callApi("POST", "/account/deletion", { password });
                if (!result.ok) return said(result.error);
                setOpen(null);
                router.refresh();
                return null;
              }}
            />
          ), true)}
        </section>
      )}
    </>
  );
}
