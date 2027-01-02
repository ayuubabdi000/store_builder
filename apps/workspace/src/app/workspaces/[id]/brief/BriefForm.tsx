"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent, type ReactNode } from "react";
import { Notice } from "@/components/Notice";
import { Price, usePrice } from "@/components/Prices";
import { callApi, type ApiError, type Brief, type BriefContent } from "@/lib/api";
import { CURRENCIES, HOME } from "@/lib/currencies";
import { remember } from "@/lib/goOn";
import { getSaver } from "./saver";

const KIND = "create_store";
type Name = keyof BriefContent;
type Question = { name: Name; label: string; hint: string; max: number; long?: boolean };

const required: Question[] = [
  {
    name: "description",
    label: "What is your business?",
    hint: "What you sell and what makes it special. At least 20 characters.",
    max: 2000,
    long: true,
  },
];

/** The AI works all of this out. Whoever knows it already can say it. */
const optional: Question[] = [
  {
    name: "category",
    label: "What kind of products?",
    hint: "For example: candles, running shoes, or handmade bags.",
    max: 60,
  },
  {
    name: "target_customers",
    label: "Who are your customers?",
    hint: "For example: parents of young children who want safe toys.",
    max: 300,
    long: true,
  },
  {
    name: "business_name",
    label: "Business name",
    hint: "If you have one already.",
    max: 80,
  },
  {
    name: "style",
    label: "Style you like",
    hint: "Colors, mood, or words. For example: calm, natural, dark green.",
    max: 300,
    long: true,
  },
  {
    name: "country",
    label: "Country of your customers",
    hint: "If your text names another country, that one counts.",
    max: 60,
  },
];


const hasDetails = ({ category, target_customers, business_name, style, country }: BriefContent) =>
  Boolean(category || target_customers || business_name || style) || country !== HOME;

/** `photos` is the place for photos of the products, if this store can have them here. */
export function BriefForm({ path, brief, locked, photos }: { path: string; brief: Brief; locked: boolean; photos?: ReactNode }) {
  const form = useRef<HTMLFormElement>(null);
  const [saver] = useState(() => getSaver(`${path}/brief`, brief));
  const { content, submitted, status } = useSyncExternalStore(
    saver.subscribe,
    saver.getState,
    () => saver.initial,
  );
  // Whoever has written details finds them open again.
  const [known, setKnown] = useState(() => hasDetails(brief));
  // After leaving at once and coming back, the page is older than what they wrote last.
  useEffect(() => {
    if (hasDetails(saver.getState().content)) setKnown(true);
  }, [saver]);
  const [problems, setProblems] = useState<Partial<Record<Name, string>>>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const price = usePrice();

  useEffect(() => saver.adopt(brief), [saver, brief]);

  // Save the last words at once when the person leaves.
  useEffect(() => {
    const leave = () => void saver.save();
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      leave();
    };
  }, [saver]);

  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [problems]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    const wrong = await saver.submit();
    setProblems(wrong?.fields ?? {});
    if (wrong) {
      setError(wrong);
      return setBusy(false);
    }
    const started = await callApi("POST", `${path}/jobs`, { kind: KIND }, price(KIND));
    if (started.ok) return router.push(`${path}/generate`); // still busy, until the other page is there
    if (started.error.code === "no_plan") {
      remember(path.split("/").pop()!);
      return router.push("/account/plan");
    }
    setError(started.error);
    setBusy(false);
  }

  function field({ name, label, hint, max, long }: Question) {
    const problem = problems[name];
    const shared = {
      id: name,
      value: content[name],
      maxLength: max,
      "aria-invalid": Boolean(problem),
      "aria-describedby": problem ? `${name}-hint ${name}-problem` : `${name}-hint`,
      onChange: (event: { target: { value: string } }) => saver.change(name, event.target.value),
    };
    return (
      <div className="field" key={name}>
        <label htmlFor={name}>{label}</label>
        <p id={`${name}-hint`} className="hint">{hint}</p>
        {long ? (
          <textarea rows={name === "description" ? 6 : 3} {...shared} />
        ) : (
          <input autoComplete="off" {...shared} />
        )}
        {problem && <p id={`${name}-problem`} className="problem">{problem}</p>}
        {long && content[name].length > max * 0.8 && (
          <p className="hint">{max - content[name].length} characters left</p>
        )}
      </div>
    );
  }

  return (
    <form ref={form} onSubmit={submit} noValidate>
      <fieldset disabled={locked}>
      <section className="card">
        <h2>Your idea</h2>
        {required.map(field)}
      </section>
      {photos}
      <details className="card" open={known}>
        <summary>More details, if you like</summary>
        <p className="hint">Leave out what you do not know. The AI suggests it, and you see it in the plan.</p>
        {optional.map(field)}
      <div className="field">
        <label htmlFor="currency">Currency for prices</label>
        <select
          id="currency"
          value={content.currency}
          onChange={(event) => saver.change("currency", event.target.value)}
        >
          {CURRENCIES.map(([code, name]) => (
            <option key={code} value={code}>
              {name} ({code})
            </option>
          ))}
        </select>
      </div>
      </details>
      </fieldset>
      {error && <Notice error={error} />}
      <div className="finish">
        <button type="submit" disabled={busy || submitted || locked}>
          {busy ? "One moment…" : "Create my business plan"}
          <Price kind={KIND} />
        </button>
        <p className="hint" role="status">
          {status === "saved" && "All changes saved"}
          {status === "saving" && "Saving…"}
          {typeof status !== "string" && `Not saved yet. ${status.message} ${status.next_action}`}
        </p>
      </div>
      <div role="status">
        {submitted && (
          <p className="success">
            <strong>Your idea is saved.</strong> Go on with your{" "}
            <Link href={`${path}/generate`}>business plan</Link>. If you change the idea, you can make a new plan here.
          </p>
        )}
      </div>
    </form>
  );
}
