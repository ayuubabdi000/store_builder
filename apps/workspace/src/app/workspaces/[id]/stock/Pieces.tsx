"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ApiResult, Stock, StockLine } from "@/lib/api";

const MOST = 99_999;
const PAUSE = 600; // several quick presses are saved once

type Props = {
  /** The product, and its size or color, for people who hear the page. */
  name: string;
  line: StockLine;
  /** The owner wants to count everything. */
  all: boolean;
  save: (quantity: number | null, seen: number | null) => Promise<ApiResult<Stock>>;
};

/** One number. It is saved by itself, a moment after the last change. */
export function Pieces({ name, line, all, save }: Props) {
  const [text, setText] = useState(line.quantity === null ? "" : String(line.quantity));
  const [counts, setCounts] = useState(line.quantity !== null);
  const [wrong, setWrong] = useState(false);
  const saved = useRef(line.quantity);
  const wanted = useRef<number | null | undefined>(undefined); // undefined: nothing waits
  const sending = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (all) setCounts(true);
  }, [all]);

  // An order, or another window, changed the number.
  useEffect(() => {
    if (wanted.current !== undefined || sending.current) return;
    saved.current = line.quantity;
    if (line.quantity !== null || document.activeElement !== field.current) {
      setText(line.quantity === null ? "" : String(line.quantity));
      setCounts(line.quantity !== null);
    }
  }, [line.quantity]);

  const send = useCallback(async () => {
    clearTimeout(timer.current);
    if (sending.current) return; // what is wanted by then follows
    sending.current = true;
    while (wanted.current !== undefined && wanted.current !== saved.current) {
      const next = wanted.current;
      const result = await save(next, saved.current);
      if (!result.ok) break;
      saved.current = next;
      if (wanted.current === next) wanted.current = undefined;
    }
    wanted.current = undefined;
    sending.current = false;
  }, [save]);

  // Nothing is lost when somebody leaves within the pause.
  useEffect(() => () => void send(), [send]);

  function want(next: number | null, soon = false) {
    wanted.current = next;
    clearTimeout(timer.current);
    if (soon) void send();
    else timer.current = setTimeout(send, PAUSE);
  }

  function write(typed: string) {
    setText(typed);
    const fits = /^\d{1,5}$/.test(typed);
    setWrong(typed !== "" && !fits);
    if (fits) want(Number(typed));
    else {
      clearTimeout(timer.current);
      wanted.current = undefined;
    }
  }

  const step = (by: number) => write(String(Math.min(MOST, Math.max(0, (Number(text) || 0) + by))));

  if (!counts)
    return (
      <div className="count">
        <span className="hint">Not counted</span>
        <button type="button" className="quiet" onClick={() => (setCounts(true), setTimeout(() => field.current?.focus()))}>
          Start counting<span className="hidden-label"> {name}</span>
        </button>
      </div>
    );
  return (
    <div className="count">
      <button type="button" className="quiet step" aria-label={`One less of ${name}`} disabled={text === "" || Number(text) === 0} onClick={() => step(-1)}>−</button>
      <input
        ref={field}
        type="text"
        inputMode="numeric"
        aria-label={`Pieces of ${name}`}
        placeholder="How many?"
        value={text}
        maxLength={5}
        aria-invalid={wrong}
        onChange={(event) => write(event.target.value.trim())}
        onBlur={() => void send()}
      />
      <button type="button" className="quiet step" aria-label={`One more of ${name}`} onClick={() => step(1)}>+</button>
      <button
        type="button"
        className="quiet"
        onClick={() => {
          setCounts(false);
          setText("");
          setWrong(false);
          want(null, true);
        }}
      >
        Stop counting<span className="hidden-label"> {name}</span>
      </button>
      {wrong && <p className="problem" role="alert">Write a whole number, from 0 to 99,999.</p>}
    </div>
  );
}
