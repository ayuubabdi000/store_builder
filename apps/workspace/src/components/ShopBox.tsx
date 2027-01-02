"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { Notice } from "@/components/Notice";
import type { ApiError } from "@/lib/api";

type Props = {
  signedIn: boolean;
  problem: ApiError | null;
  busy: boolean;
  begin: (shop: string) => void;
  /** The other way to begin, inside of the same box. */
  children: ReactNode;
};

/** For people who sell already: one line for the name of their shop, which the first step then knows. */
export function ShopBox({ signedIn, problem, busy, begin, children }: Props) {
  const [shop, setShop] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!busy) begin(shop.trim());
  }

  return (
    <form className="chat" onSubmit={submit} noValidate>
      {problem && <Notice error={problem} />}
      <div className="chat-box shop">
        <label htmlFor="shop" className="hidden-label">Name of your shop</label>
        <input
          id="shop"
          maxLength={80}
          autoComplete="organization"
          value={shop}
          placeholder="Name of your shop"
          onChange={(event) => setShop(event.target.value)}
        />
        <div className="chat-tools">
          {children}
          <button type="submit" disabled={busy}>{busy ? "One moment…" : "Begin with my shop"}</button>
        </div>
      </div>
      <p className="hint">
        {signedIn ? "Next, you add your number, your photos, and your prices." : "You need no website. You make an account next."}
      </p>
    </form>
  );
}
