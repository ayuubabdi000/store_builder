"use client";

import { useEffect, useId, useRef } from "react";
import { RatesNote } from "@/components/RatesNote";
import type { Loss } from "@/lib/api";
import { agreedSum, lossLine } from "@/lib/costs";

type Props = { losses: Loss[]; busy: boolean; /** Gets the sum of what was read. */ agree: (sum: number) => void; back: () => void };

const SHOWN = 10;

/** Before something is sold for less than it costs. The owner decides, after reading how much. */
export function LossQuestion({ losses, busy, agree, back }: Props) {
  const id = useId();
  const title = useRef<HTMLParagraphElement>(null);
  useEffect(() => title.current?.focus(), [losses]);
  const day = losses.find((one) => one.rate_day)?.rate_day;
  return (
    <div className="notice loss" role="alertdialog" aria-labelledby={id}>
      <p id={id} ref={title} tabIndex={-1}><strong>You would lose money with this.</strong></p>
      <ul>
        {losses.slice(0, SHOWN).map((one) => <li key={one.product_id}>{lossLine(one)}</li>)}
        {losses.length > SHOWN && <li>and {losses.length - SHOWN} more</li>}
      </ul>
      {day && <RatesNote day={day} />}
      <div className="actions">
        <button type="button" className="quiet" disabled={busy} onClick={back}>Go back</button>
        <button type="button" className="quiet" disabled={busy} onClick={() => agree(agreedSum(losses))}>Save it all the same</button>
      </div>
    </div>
  );
}
