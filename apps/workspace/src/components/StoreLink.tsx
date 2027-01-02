"use client";

import { useRef, useState } from "react";

export function ShareStore({ url, name }: { url: string; name: string }) {
  return (
    <a className="pill light" href={`https://wa.me/?text=${encodeURIComponent(`${name}: ${url}`)}`} target="_blank" rel="noreferrer">
      Share with WhatsApp
    </a>
  );
}

/** The address of a store that is online: to open, to copy, and to send with WhatsApp. */
export function StoreLink({ url, name }: { url: string; name: string }) {
  const [said, setSaid] = useState("");
  const shown = useRef<HTMLElement>(null);

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setSaid("Copied. You can paste it anywhere.");
    } catch {
      // Some browsers do not allow it. Then the address is marked, so that the owner can copy it.
      if (shown.current) getSelection()?.selectAllChildren(shown.current);
      setSaid("Your browser did not allow it. The address is marked, so you can copy it yourself.");
    }
  }

  return (
    <div className="store-link">
      <strong ref={shown} className="address">{url}</strong>
      <div className="actions">
        <a className="pill" href={url} target="_blank" rel="noreferrer">Open my store</a>
        <button type="button" className="quiet" onClick={copy}>Copy the link</button>
        <ShareStore url={url} name={name} />
      </div>
      <p role="status" className="hint">{said}</p>
    </div>
  );
}
