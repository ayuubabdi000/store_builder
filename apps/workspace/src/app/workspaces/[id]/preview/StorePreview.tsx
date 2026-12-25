"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

const SIZES = [
  { name: "Phone", width: "390px" },
  { name: "Tablet", width: "820px" },
  { name: "Computer", width: "100%" },
] as const;

/** Shows the store, or a change to it, in a frame. Its address works once, so every opening asks for a new one. */
export function StorePreview({ path, change }: { path: string; change?: string }) {
  const [address, setAddress] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [size, setSize] = useState<(typeof SIZES)[number]>(SIZES[2]);
  const started = useRef(false);

  const open = useCallback(async () => {
    setError(null);
    const made = await callApi<{ address: string }>("POST", `${path}/previews`, {
      change_id: change ?? null,
    });
    if (made.ok) setAddress(made.data.address);
    else setError(made.error);
  }, [path, change]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    void open();
  }, [open]);

  return (
    <>
      {error && <Notice error={error} />}
      <div className="preview-bar">
        <p>
          <strong>Private preview.</strong> Only you can see this. It closes after 30 minutes.
        </p>
        <div className="actions" role="group" aria-label="Screen size">
          {SIZES.map((one) => (
            <button
              key={one.name}
              type="button"
              className="quiet"
              aria-pressed={one === size}
              onClick={() => setSize(one)}
            >
              {one.name}
            </button>
          ))}
        </div>
        <button type="button" className="quiet" onClick={() => void open()}>
          Open again
        </button>
        {!change && (
          <>
            <Link className="pill light" href={`${path}/edit`}>
              Change how it looks
            </Link>
            <Link className="pill light" href={`${path}/orders`}>
              Test orders
            </Link>
            <Link className="pill" href={`${path}/deploy`}>
              Publish
            </Link>
          </>
        )}
      </div>
      {address && (
        // The store may run its own scripts, but it cannot leave the frame or open windows.
        <iframe
          key={address}
          className="store-frame"
          style={{ width: size.width }}
          title={change ? "Your store with this change" : "Your store"}
          src={address}
          sandbox="allow-scripts allow-same-origin allow-forms"
          referrerPolicy="no-referrer"
        />
      )}
    </>
  );
}
