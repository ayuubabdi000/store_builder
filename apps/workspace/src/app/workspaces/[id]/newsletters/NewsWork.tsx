"use client";

import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { ask } from "@/lib/ask";
import { callApi, type ApiError, type Newsletter, type Newsletters, type Reader } from "@/lib/api";
import { date } from "@/lib/texts";

const STATES = { draft: "Draft", sending: "On its way", sent: "Sent", stopped: "Stopped" };
const people = (count: number) => (count === 1 ? "1 person" : `${count} people`);

/** Writing, looking at it, and sending. Words only: a link of the owner would look like fraud. */
export function NewsWork({ path, first, firstReaders }: { path: string; first: Newsletters; firstReaders: Reader[] }) {
  const [news, setNews] = useState(first);
  const [readers, setReaders] = useState(firstReaders);
  const [open, setOpen] = useState<Newsletter | "new" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState("");

  async function run(method: string, place: string, done: string, body?: unknown) {
    setBusy(true);
    setError(null);
    setSaid("");
    const result = await callApi<Newsletters>(method, `${path}/newsletters${place}`, body);
    setBusy(false);
    if (!result.ok) return void setError(result.error);
    setNews(result.data);
    setOpen(null);
    setSaid(done);
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = { subject: String(form.get("subject")), text: String(form.get("text")) };
    void run(open === "new" ? "POST" : "PUT", open === "new" || !open ? "" : `/${open.id}`, "Your draft is saved.", body);
  }

  async function send(one: Newsletter) {
    const long = news.days > 1 ? ` It takes about ${news.days} days, because only some emails can go out each day.` : "";
    if (await ask(`Send “${one.subject}” to ${people(news.readers)}? Nobody can take it back.${long}`, "Yes, send it", "Not yet")) {
      void run("POST", `/${one.id}/send`, "It is on its way.");
    }
  }

  async function end(reader: Reader) {
    if (!(await ask(`Take ${reader.email} off your list?`, "Yes, take it off", "No", true))) return;
    const result = await callApi("DELETE", `${path}/readers/${reader.id}`);
    if (!result.ok) return setError(result.error);
    setReaders((now) => now.filter((one) => one.id !== reader.id));
    setNews((now) => ({ ...now, readers: now.readers - 1 }));
  }

  return (
    <>
      {error && <Notice error={error} />}
      <p role="status" className={said ? "success" : undefined}>{said}</p>
      {open ? (
        <form className="card" onSubmit={save}>
          <h2>{open === "new" ? "New newsletter" : "Change it"}</h2>
          <label htmlFor="news-subject">Subject</label>
          <input id="news-subject" name="subject" required maxLength={120} defaultValue={open === "new" ? "" : open.subject} />
          <label htmlFor="news-text">Text</label>
          <textarea id="news-text" name="text" required maxLength={3000} rows={8} defaultValue={open === "new" ? "" : open.text} aria-describedby="news-hint" />
          <p id="news-hint" className="hint">Only words. An empty line begins a new paragraph. We add your logo, a button to your store, and how to stop it.</p>
          <div className="actions">
            <button type="submit" disabled={busy}>{busy ? "One moment…" : "Save the draft"}</button>
            <button type="button" className="quiet" onClick={() => setOpen(null)}>Cancel</button>
          </div>
        </form>
      ) : (
        <section className="card" aria-label="Your readers now">
          <p><strong>{people(news.readers)}</strong> {news.readers === 1 ? "reads" : "read"} it. You can send {news.left} more in these 30 days.</p>
          <div className="actions"><button type="button" onClick={() => setOpen("new")}>Write a newsletter</button></div>
        </section>
      )}
      {news.newsletters.map((one) => (
        <section key={one.id} className="card" aria-labelledby={`news-${one.id}`}>
          <h2 id={`news-${one.id}`}>{one.subject} <span className="tag">{STATES[one.state]}</span></h2>
          {one.text.split(/\n\n+/).map((part, index) => <p key={index} className="address lines">{part}</p>)}
          {one.sent_at && (
            <p className="hint">
              {date(one.sent_at)}, to {people(one.to)}. Arrived: {one.arrived}. {one.waiting > 0 && `Waiting: ${one.waiting}. `}
              {one.spam > 0 && `Marked as spam: ${one.spam}.`}
            </p>
          )}
          <div className="actions">
            {one.state === "draft" && (
              <>
                <button type="button" disabled={busy || news.readers === 0 || news.left === 0} onClick={() => send(one)}>Send it to {people(news.readers)}</button>
                <button type="button" className="quiet" disabled={busy} onClick={() => setOpen(one)}>Change it</button>
                <button type="button" className="quiet danger" disabled={busy} onClick={() => run("DELETE", `/${one.id}`, "The draft is deleted.")}>Delete it</button>
              </>
            )}
            {one.state === "sending" && <button type="button" className="quiet danger" disabled={busy} onClick={() => run("DELETE", `/${one.id}`, "It is stopped. What went out stays out.")}>Stop it</button>}
          </div>
        </section>
      ))}
      {readers.length > 0 && (
        <details className="card">
          <summary>Your readers</summary>
          <ul className="plain-list">
            {readers.map((one) => (
              <li key={one.id}>
                <span className="address">{one.email}</span> <span className="hint">since {date(one.since)}</span>
                <button type="button" className="quiet" aria-label={`Take off ${one.email}`} onClick={() => end(one)}>Take off</button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
