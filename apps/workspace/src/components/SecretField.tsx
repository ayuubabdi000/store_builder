"use client";

import { useState, type ComponentProps } from "react";

/** A password that can be shown, so that a long one is typed right the first time. */
export function SecretField({ words, ...field }: Omit<ComponentProps<"input">, "type"> & { words: { show: string; hide: string; password: string } }) {
  const [shown, setShown] = useState(false);
  return (
    <span className="secret">
      <input {...field} type={shown ? "text" : "password"} autoCapitalize="none" spellCheck={false} />
      <button type="button" className="quiet" aria-controls={field.id} onClick={() => setShown(!shown)}>
        {shown ? words.hide : words.show}<span className="hidden-label">: {words.password}</span>
      </button>
    </span>
  );
}
