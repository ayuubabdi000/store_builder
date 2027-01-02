"use client";

import type { FormEvent, ReactNode } from "react";
import { Icon } from "@/components/Icon";
import { Price } from "@/components/Prices";
import { enterSends } from "@/lib/enter";

type Props = {
  id: string;
  /** What the box is for. People who cannot see it hear this. */
  label: string;
  placeholder: string;
  hint?: ReactNode;
  /** What the button does, and the kind of AI work it starts, for its price. */
  button: string;
  kind?: string;
  max: number;
  value: string;
  change: (value: string) => void;
  send: () => void;
  busy: boolean;
  /** Too short, or not possible now. */
  closed?: boolean;
  problem?: string | null;
  children?: ReactNode;
};

/** The box at the bottom of a talk, to say in words what should be different. */
export function Composer({ id, label, placeholder, hint, button, kind, max, value, change, send, busy, closed, problem, children }: Props) {
  const ready = !busy && !closed;
  const described = [hint && `${id}-hint`, problem && `${id}-problem`].filter(Boolean).join(" ");
  return (
    <form
      className="composer"
      noValidate
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        send();
      }}
    >
      {children}
      <label htmlFor={id} className="hidden-label">{label}</label>
      <div className="chat-box line">
        <textarea
          id={id}
          rows={1}
          maxLength={max}
          placeholder={placeholder}
          value={value}
          aria-invalid={Boolean(problem)}
          aria-describedby={described || undefined}
          onChange={(event) => change(event.target.value)}
          onKeyDown={(event) => enterSends(event, ready && Boolean(value.trim()))}
        />
        <button type="submit" className="send" disabled={!ready} title={button}>
          <span className="hidden-label">{busy ? "One moment…" : button}</span>
          {kind && <Price kind={kind} />}
          <Icon name="send" />
        </button>
      </div>
      {problem && <p id={`${id}-problem`} className="problem">{problem}</p>}
      {hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
    </form>
  );
}
