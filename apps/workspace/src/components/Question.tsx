"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { IdeaBox } from "@/components/IdeaBox";
import { ShopBox } from "@/components/ShopBox";
import { callApi, type ApiError, type Workspace } from "@/lib/api";
import { ideaBeforeSignIn, shopBeforeSignIn, unsavedBusiness, wayBeforeSignIn } from "@/lib/unsaved";

type Props = {
  signedIn: boolean;
  /** Whoever has stores already came for them. So their page begins with those, and asks here again. */
  hasStores?: boolean;
};

/**
 * One box begins a new store. Most people who come sell already, in a shop or on WhatsApp, so it asks for their shop first,
 * and an idea is the second way (012, FR-1101). What was written or chosen waits for people who sign up first.
 */
export function Question({ signedIn, hasStores = false }: Props) {
  const router = useRouter();
  const [onlyIdea, setOnlyIdea] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const switched = useRef(false);
  const Title = hasStores ? "h2" : "h1";

  async function begin(shop: string) {
    if (!signedIn) {
      ideaBeforeSignIn.write(null); // the newest choice counts
      wayBeforeSignIn.write("own");
      shopBeforeSignIn.write(shop || null);
      return router.push("/register");
    }
    setBusy(true);
    setError(null);
    wayBeforeSignIn.write(null); // before asking, so that no second store is made by going back
    const made = await callApi<Workspace>("POST", "/workspaces", { way: "own" });
    if (!made.ok) {
      setError(made.error);
      return setBusy(false);
    }
    const path = `/workspaces/${made.data.id}`;
    if (shop) unsavedBusiness.write(path, { name: shop }); // the first step begins with it
    shopBeforeSignIn.write(null);
    router.push(`${path}/own/business`);
  }

  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    if (ideaBeforeSignIn.read()) return setOnlyIdea(true);
    // They have chosen already, before they signed up. Somebody with stores may want one of those instead.
    if (signedIn && !hasStores && wayBeforeSignIn.read() === "own") void begin(shopBeforeSignIn.read() ?? "");
  });

  // The other box gets the keyboard, but only when somebody asked for it.
  useEffect(() => {
    if (switched.current) document.getElementById(onlyIdea ? "idea" : "shop")?.focus();
  }, [onlyIdea]);

  function change(idea: boolean) {
    switched.current = true;
    setError(null);
    setOnlyIdea(idea);
  }

  if (onlyIdea)
    return (
      <>
        <Title>What do you want to sell?</Title>
        <p>Write it in your own words. The AI suggests the rest, and you can change all of it.</p>
        <IdeaBox signedIn={signedIn} problem={error} waits={busy}>
          <button type="button" className="quiet" onClick={() => change(false)}>
            <Icon name="shop" /> I already sell
          </button>
        </IdeaBox>
      </>
    );
  return (
    <>
      <Title>{hasStores ? "Open another store" : "Put your shop online"}</Title>
      <p>Bring your own photos and prices. Your customers order online and pay you directly.</p>
      <ShopBox signedIn={signedIn} problem={error} busy={busy} begin={(shop) => void begin(shop)}>
        <button type="button" className="quiet" disabled={busy} onClick={() => change(true)}>
          I only have an idea
        </button>
      </ShopBox>
    </>
  );
}
