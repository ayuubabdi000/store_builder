"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { IdeaBox } from "@/components/IdeaBox";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Workspace } from "@/lib/api";
import { ideaBeforeSignIn, wayBeforeSignIn } from "@/lib/unsaved";

type Props = {
  signedIn: boolean;
  /** Whoever has stores already came for them. So their page begins with those, and asks here again. */
  hasStores?: boolean;
};

/** One question decides how a new store begins (012, FR-1101). The answer waits for people who sign up first. */
export function Question({ signedIn, hasStores = false }: Props) {
  const router = useRouter();
  const [idea, setIdea] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false); // only a choice moves the keyboard, and not opening the page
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
    if (ideaBeforeSignIn.read()) setIdea(true);
    // They have answered already, before they signed up. Somebody with stores may want one of those instead.
    else if (signedIn && !hasStores && wayBeforeSignIn.read() === "own") void begin();
  });
  useEffect(() => {
    if (moved.current) (idea ? document.getElementById("idea") : title.current)?.focus();
  }, [idea]);

  function choose(next: boolean) {
    moved.current = true;
    wayBeforeSignIn.write(null);
    setIdea(next);
  }

  if (idea)
    return (
      <>
        <Title ref={title} tabIndex={-1}>What will you sell?</Title>
        <p>Describe your idea in your own words. The AI suggests the rest, and you can change it.</p>
        <IdeaBox signedIn={signedIn} />
        <button type="button" className="other-answer" onClick={() => choose(false)}>I already sell something</button>
      </>
    );
  return (
    <>
      <Title ref={title} tabIndex={-1}>Do you already sell?</Title>
      <p>Your answer decides how we begin. You can change it later.</p>
      {error && <Notice error={error} />}
      <div className="answers">
        <button type="button" disabled={busy} onClick={begin}>
          <strong>{busy ? "One moment…" : "I already sell"}</strong>
          <span>On WhatsApp, on Facebook, or in a shop. Bring your name, your products, and your photos.</span>
        </button>
        <button type="button" disabled={busy} onClick={() => choose(true)}>
          <strong>I have an idea</strong>
          <span>Describe it in one sentence. The AI suggests a plan, a brand, and products.</span>
        </button>
      </div>
    </>
  );
}
