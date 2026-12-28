"use client";

import type { ApiError, StoreState } from "@/lib/api";

type Props = {
  store: StoreState;
  busy: boolean;
  act: (method: string, target: string, body?: unknown) => Promise<ApiError | null>;
};

/** Whether search engines may show the store. Only a store with real orders has the choice. */
export function Listed({ store, busy, act }: Props) {
  if (!store.can_be_listed) return null;
  return (
    <section className="card" aria-labelledby="listed">
      <h2 id="listed">Search engines</h2>
      <p>
        {store.listed
          ? "Search engines such as Google may show your store. It can take weeks until they do."
          : "Search engines such as Google stay away from your store. Only people who have its address find it."}
      </p>
      <button
        type="button"
        className="quiet"
        disabled={busy}
        onClick={() => act("PUT", "/store/settings", { language: store.language, listed: !store.listed })}
      >
        {store.listed ? "Keep search engines away" : "Allow search engines"}
      </button>
    </section>
  );
}
