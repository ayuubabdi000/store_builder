"use client";

import { useId, useState, type FormEvent } from "react";
import type { ApiError, Catalog } from "@/lib/api";

type Props = {
  question: Catalog["questions"][number];
  busy: boolean;
  send: (body: unknown) => Promise<ApiError | null>;
};

/** Sizes are never guessed, so the owner is asked for them. */
export function SizeQuestion({ question, busy, send }: Props) {
  const id = useId();
  const [answer, setAnswer] = useState("");
  const [problem, setProblem] = useState("");
  const { category, products } = question;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const failed = await send({ category, answer });
    setProblem(failed?.fields?.answer ?? "");
  }

  return (
    <form className="card ask" onSubmit={submit} noValidate>
      <div className="field">
        <label htmlFor={id}>Which sizes are available for {category}?</label>
        <p id={`${id}-hint`} className="hint">
          The supplier does not list sizes for: {products.join("; ")}. Ask the supplier, then write
          them like S, M, L or 38 to 45.
        </p>
        <div className="ask-row">
          <input
            id={id}
            autoComplete="off"
            maxLength={300}
            value={answer}
            aria-invalid={Boolean(problem)}
            aria-describedby={`${id}-hint ${id}-problem`}
            onChange={(event) => setAnswer(event.target.value)}
          />
          <button type="submit" disabled={busy || !answer.trim()}>Save sizes</button>
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => void send({ category, no_sizes: true })}
          >
            These need no sizes
          </button>
        </div>
        <p id={`${id}-problem`} className="problem" role="alert">{problem}</p>
      </div>
    </form>
  );
}
