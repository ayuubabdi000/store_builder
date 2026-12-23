"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError, Brief, BriefContent } from "@/lib/api";
import { getSaver } from "./saver";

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
];

const optional: Question[] = [
  {
    name: "business_name",
    label: "Business name",
    hint: "Leave this empty to get a suggestion.",
    max: 80,
  },
  {
    name: "style",
    label: "Style you like",
    hint: "Colors, mood, or words. For example: calm, natural, dark green.",
    max: 300,
    long: true,
  },
];

const currencies = [
  ["USD", "US dollar"],
  ["EUR", "Euro"],
  ["GBP", "British pound"],
  ["CAD", "Canadian dollar"],
  ["AUD", "Australian dollar"],
  ["INR", "Indian rupee"],
  ["AED", "UAE dirham"],
  ["KES", "Kenyan shilling"],
  ["NGN", "Nigerian naira"],
  ["ZAR", "South African rand"],
];

export function BriefForm({ path, brief, locked }: { path: string; brief: Brief; locked: boolean }) {
  const form = useRef<HTMLFormElement>(null);
  const [saver] = useState(() => getSaver(`${path}/brief`, brief));
  const { content, submitted, status } = useSyncExternalStore(
    saver.subscribe,
    saver.getState,
    () => saver.initial,
  );
  const [problems, setProblems] = useState<Partial<Record<Name, string>>>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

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
    const failed = await saver.submit();
    setProblems(failed?.fields ?? {});
    setError(failed);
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
      <section className="card">
        <h2>Optional details</h2>
        {optional.map(field)}
      <div className="field">
        <label htmlFor="currency">Currency for prices</label>
        <select
          id="currency"
          value={content.currency}
          onChange={(event) => saver.change("currency", event.target.value)}
        >
          {currencies.map(([code, name]) => (
            <option key={code} value={code}>
              {name} ({code})
            </option>
          ))}
        </select>
      </div>
      </section>
      </fieldset>
      {error && <Notice error={error} />}
      <div className="finish">
        <button type="submit" disabled={busy || submitted || locked}>
          {busy ? "Submitting…" : "Submit brief"}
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
            <strong>Your brief is submitted.</strong> Next, turn it into a{" "}
            <Link href={`${path}/generate`}>business plan</Link>. If you change the brief, submit it
            again.
          </p>
        )}
      </div>
    </form>
  );
}
