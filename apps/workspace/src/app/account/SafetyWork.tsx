"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, type ApiError, type Device, type SecondStep } from "@/lib/api";
import { dayIn, explain, fill, textsFor, type Language } from "@/lib/language";

type Open = "on" | "spare" | "off" | null;

/** Switches the second step on and off, and shows spare codes once. */
export function SecondStepCard({ state, language }: { state: SecondStep; language: Language }) {
  const router = useRouter();
  const id = useId();
  const all = textsFor(language);
  const t = all.second;
  const [open, setOpen] = useState<Open>(null);
  const [connect, setConnect] = useState<{ key: string; link: string } | null>(null);
  const [codes, setCodes] = useState<string[]>([]);
  const [isOff, setIsOff] = useState(false);
  const title = useRef<HTMLHeadingElement>(null);
  const on = state.on_since !== null;

  useEffect(() => {
    if (codes.length > 0 || connect) title.current?.focus();
  }, [codes, connect]);

  if (!state.offered && !on) return null;
  const words = { label: all.form.yourPassword, cancel: all.form.cancel, busy: all.form.busy };

  function show(found: string[]) {
    setConnect(null);
    setOpen(null);
    setCodes(found);
    router.refresh();
  }

  const codeField = (
    <>
      <label htmlFor={`${id}-code`}>{t.code}</label>
      <input id={`${id}-code`} name="code" type="text" required maxLength={20} autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} autoFocus aria-describedby={`${id}-hint`} />
      <p id={`${id}-hint`} className="hint">{t.askHint}</p>
    </>
  );

  return (
    <section className="card" aria-labelledby="second-title">
      <h2 id="second-title" ref={title} tabIndex={-1}>
        {t.title} <span className={on ? "tag good" : "tag"}>{on ? t.isOn : t.isOff}</span>
      </h2>
      <p>{t.text}</p>
      {on && <p className="hint">{fill(t.since, { date: dayIn(language, state.on_since!), left: String(state.spare_left) })}</p>}
      {isOff && !on && <p className="success" role="status">{t.nowOff}</p>}

      {codes.length > 0 && (
        <div className="notice">
          <p><strong>{t.spareTitle}</strong> {t.spareText}</p>
          <ul className="spare-codes">{codes.map((one) => <li key={one}><code>{one}</code></li>)}</ul>
          <div className="actions"><button type="button" onClick={() => setCodes([])}>{t.written}</button></div>
        </div>
      )}

      {connect ? (
        <Confirm connect={connect} language={language} done={show} cancel={() => setConnect(null)} />
      ) : open === "on" ? (
        <PasswordForm
          button={t.next}
          words={words}
          cancel={() => setOpen(null)}
          send={async (password) => {
            const result = await callApi<{ key: string; link: string }>("POST", "/account/second-step", { password });
            if (!result.ok) return explain(all, result.error);
            setConnect(result.data);
            return null;
          }}
        />
      ) : open ? (
        <PasswordForm
          key={open}
          button={open === "off" ? t.off : t.newSpare}
          words={words}
          cancel={() => setOpen(null)}
          send={async (password, form) => {
            const body = { password, code: String(form.get("code")) };
            const result =
              open === "off"
                ? await callApi<undefined>("DELETE", "/account/second-step", body)
                : await callApi<{ codes: string[] }>("POST", "/account/second-step/spare", body);
            if (!result.ok) return explain(all, result.error);
            setIsOff(open === "off");
            show(result.data?.codes ?? []);
            return null;
          }}
        >
          {codeField}
        </PasswordForm>
      ) : (
        <div className="actions">
          {on ? (
            <>
              <button type="button" className="quiet" onClick={() => { setCodes([]); setOpen("spare"); }}>{t.newSpare}…</button>
              <button type="button" className="quiet" onClick={() => { setCodes([]); setOpen("off"); }}>{t.off}…</button>
            </>
          ) : (
            <button type="button" className="quiet" onClick={() => { setIsOff(false); setOpen("on"); }}>{t.on}…</button>
          )}
        </div>
      )}
    </section>
  );
}

type ConfirmProps = {
  connect: { key: string; link: string };
  language: Language;
  done: (codes: string[]) => void;
  cancel: () => void;
};

/** Connects the app, and proves it with one code. */
function Confirm({ connect, language, done, cancel }: ConfirmProps) {
  const id = useId();
  const all = textsFor(language);
  const t = all.second;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code"));
    setBusy(true);
    const result = await callApi<{ codes: string[] }>("POST", "/account/second-step/confirm", { code });
    setBusy(false);
    if (result.ok) done(result.data.codes);
    else setError(explain(all, result.error));
  }

  return (
    <form className="confirm" method="post" onSubmit={send}>
      <ol className="connect">
        <li>{t.stepApp}</li>
        <li>
          {t.stepKey}{" "}
          <strong className="address"><code>{connect.key.match(/.{4}/g)?.join(" ")}</code></strong>
          <br />
          <a href={connect.link}>{t.openApp}</a>
        </li>
        <li>{t.stepCode}</li>
      </ol>
      {error && <Notice error={error} />}
      <label htmlFor={id}>{t.appCode}</label>
      <input id={id} name="code" type="text" inputMode="numeric" required maxLength={7} autoComplete="one-time-code" />
      <div className="actions">
        <button type="submit" disabled={busy}>{busy ? all.form.busy : t.on}</button>
        <button type="button" className="quiet" onClick={cancel}>{all.form.cancel}</button>
      </div>
    </form>
  );
}

/** Where this person is signed in. */
export function DevicesCard({ devices, language }: { devices: Device[]; language: Language }) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.second;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function end(id: string) {
    setBusy(true);
    const result = await callApi("DELETE", `/account/sessions/${id}`);
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    router.refresh();
  }

  return (
    <section className="card" aria-labelledby="where">
      <h2 id="where">{t.where}</h2>
      {error && <Notice error={error} />}
      <ul className="plain-list">
        {devices.map((one) => (
          <li key={one.id}>
            <strong>{one.about ?? t.unknown} {one.here && <span className="tag good">{t.here}</span>}</strong>
            <span className="hint">
              {fill(t.signedIn, { date: dayIn(language, one.created_at) })}
              {one.seen_on && ` ${fill(t.seen, { date: dayIn(language, one.seen_on) })}`}
            </span>
            {!one.here && (
              <span>
                <button type="button" className="quiet" disabled={busy} onClick={() => end(one.id)}>
                  {t.end}<span className="hidden-label"> {one.about ?? t.unknown}</span>
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
