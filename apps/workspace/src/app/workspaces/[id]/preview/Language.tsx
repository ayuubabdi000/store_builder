"use client";

import { useState } from "react";
import type { ApiError, StoreState } from "@/lib/api";

const NAMES = { en: "English", so: "Somali" };

type Props = {
  store: StoreState;
  busy: boolean;
  act: (method: string, target: string, body?: unknown) => Promise<ApiError | null>;
};

/** The language of the store's buttons and messages. Only shown if there is a choice. */
export function Language({ store, busy, act }: Props) {
  const [language, setLanguage] = useState(store.language);
  if (store.languages.length < 2) return null;
  return (
    <section className="card" aria-labelledby="language">
      <h2 id="language">Language of your store</h2>
      <p>Buttons and messages use this language. Your own texts stay as you wrote them.</p>
      <div className="field">
        <label htmlFor="store-language">Language</label>
        <select
          id="store-language"
          value={language}
          onChange={(event) => setLanguage(event.target.value as StoreState["language"])}
        >
          {store.languages.map((one) => (
            <option key={one} value={one}>
              {NAMES[one]}
            </option>
          ))}
        </select>
      </div>
      <button
        type="button"
        disabled={busy || language === store.language}
        onClick={() => act("PUT", "/store/settings", { language, listed: store.listed })}
      >
        Save the language
      </button>
    </section>
  );
}
