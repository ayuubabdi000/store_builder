"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { ShopSketch, type Shown } from "@/components/ShopSketch";
import { StorePreview } from "@/app/workspaces/[id]/preview/StorePreview";

type Side = Shown & {
  /** The number of the real store, once the page wants to show it. */
  version: number | null;
  /** There is a real store, but opening it is work for the server, so somebody has to ask for it. */
  offered: boolean;
};

const Tell = createContext<(part: Partial<Side>) => void>(() => {});

/** What is made on this page is seen in the store beside it, before anything is saved. Elsewhere it does nothing. */
export function useSide(part: Partial<Side>) {
  const tell = useContext(Tell);
  const now = JSON.stringify(part);
  useEffect(() => tell(JSON.parse(now) as Partial<Side>), [tell, now]);
}

/** A talk, and the store beside it. Below it on a small screen. */
export function StoreSide({ path, first, children }: { path: string; first: Shown; children: ReactNode }) {
  const [side, setSide] = useState<Side>({ ...first, version: null, offered: false });
  const [asked, setAsked] = useState(false);
  const tell = useCallback((part: Partial<Side>) => setSide((now) => ({ ...now, ...part })), []);
  const real = side.version !== null || asked;
  return (
    <div className="talk-split">
      <div className="talk">
        <Tell value={tell}>{children}</Tell>
      </div>
      <aside className="store-side" id="store-side" aria-label="Your store so far">
        {real ? (
          <StorePreview key={side.version} path={path} />
        ) : (
          <figure>
            <ShopSketch path={path} shown={side} look="strong" />
            <figcaption className="hint">
              {side.brand ? "A sketch of your store. Only you see it." : "Your store grows here. Its name and colors come after the plan."}
            </figcaption>
            {side.offered && <button type="button" className="quiet" onClick={() => setAsked(true)}>Show my store here</button>}
          </figure>
        )}
      </aside>
    </div>
  );
}
