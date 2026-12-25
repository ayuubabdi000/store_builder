"use client";

import { useState, type FormEvent } from "react";

type Props = { questions: string[]; busy: boolean; send: (answers: string[]) => void };

export function Questions({ questions, busy, send }: Props) {
  const [answers, setAnswers] = useState(() => questions.map(() => ""));

  function submit(event: FormEvent) {
    event.preventDefault();
    send(answers);
  }

  return (
    <form onSubmit={submit}>
      <section className="questions">
        <div className="field">
          <h2>A few questions first</h2>
          <p className="hint">Leave an answer empty to let Store Builder decide.</p>
        </div>
        {questions.map((question, index) => (
          <div className="field" key={question}>
            <label htmlFor={`answer-${index}`}>{question}</label>
            <input
              id={`answer-${index}`}
              autoComplete="off"
              maxLength={300}
              value={answers[index]}
              onChange={(event) =>
                setAnswers(answers.map((old, i) => (i === index ? event.target.value : old)))
              }
            />
          </div>
        ))}
        <button type="submit" disabled={busy}>
          {busy ? "Sending…" : "Send answers"}
        </button>
      </section>
    </form>
  );
}
