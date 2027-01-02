"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { IdeaBox } from "@/components/IdeaBox";
import { callApi, type ApiError, type Workspace } from "@/lib/api";
import { ideaBeforeSignIn, wayBeforeSignIn } from "@/lib/unsaved";

type Props = {
  signedIn: boolean;
  /** Whoever has stores already came for them. So their page begins with those, and asks here again. */
  hasStores?: boolean;
};

/**
 * One box begins a new store: with an idea, or by bringing what somebody sells already (012, FR-1101).
 * What was written or chosen waits for people who sign up first.
 */
export function Question({ signedIn, hasStores = false }: Props) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const Title = hasStores ? "h2" : "h1";

  async function begin() {
    if (!signedIn) {
      wayBeforeSignIn.write("own");
      return router.push("/register");
    }
    setBusy(true);
    setError(null);
    wayBeforeSignIn.write(null); // before asking, so that no second store is made by going back
    const made = await callApi<Workspace>("POST", "/workspaces", { way: "own" });
    if (made.ok) return router.push(`/workspaces/${made.data.id}/own/business`);
    setError(made.error);
    setBusy(false);
  }

  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    // They have chosen already, before they signed up. Somebody with stores may want one of those instead.
    if (signedIn && !hasStores && !ideaBeforeSignIn.read() && wayBeforeSignIn.read() === "own") void begin();
  });

  return (
    <>
      <Title>{hasStores ? "What should we open next?" : "What do you want to sell?"}</Title>
      <p>Write it in your own words. The AI suggests the rest, and you can change all of it.</p>
      <IdeaBox signedIn={signedIn} problem={error} waits={busy}>
        <button type="button" className="quiet" disabled={busy} onClick={begin}>
          <Icon name="shop" /> {busy ? "One moment…" : "I already sell"}
        </button>
      </IdeaBox>
    </>
  );
}
