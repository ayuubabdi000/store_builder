"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

const SIZES = [
  { name: "Phone", icon: "phone", width: 390 },
  { name: "Tablet", icon: "tablet", width: 820 },
  { name: "Computer", icon: "computer", width: 1280 },
] as const;
const HEIGHT = "max(32rem, 100vh - 14rem)"; // the same as in globals.css
const ROOM = 700; // with less room than this, a store for computers would be too small to read

/** Shows the store, or a change to it, in a frame. Its address works once, so every opening asks for a new one. */
export function StorePreview({ path, change }: { path: string; change?: string }) {
  const [address, setAddress] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [size, setSize] = useState<(typeof SIZES)[number]>(SIZES[2]);
  const [shown, setShown] = useState(false); // whether the store has answered
  const started = useRef(false);
  const box = useRef<HTMLDivElement>(null);
  const [room, setRoom] = useState(0); // how wide the place for the store is

  useEffect(() => {
    const place = box.current!;
    if (place.clientWidth < ROOM) setSize(SIZES[0]);
    const watch = new ResizeObserver(() => setRoom(place.clientWidth));
    watch.observe(place);
    return () => watch.disconnect();
  }, []);
  // A phone is never made smaller, because real ones are narrower too. The others are shown as a whole.
  const wide = size.name === "Phone" ? Math.min(size.width, room) : size.name === "Computer" ? Math.max(size.width, room) : size.width;
  const scale = room ? Math.min(1, room / wide) : 1;

  const open = useCallback(async () => {
    setError(null);
    setShown(false);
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
    <div className="store-view" data-size={size.name}>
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
              <Icon name={one.icon} /> <span>{one.name}</span>
            </button>
          ))}
        </div>
        <button type="button" className="quiet" onClick={() => void open()}>
          Open again
        </button>
      </div>
      {!shown && !error && <p className="opening" role="status">Opening your store…</p>}
      <div className="store-place" ref={box}>
        {address && (
          // The store may run its own scripts, but it cannot leave the frame or open windows.
          <iframe
            key={address}
            className={shown ? "store-frame" : "store-frame waits"}
            onLoad={() => setShown(true)}
            style={{ width: wide, ...(scale < 1 && { height: `calc(${HEIGHT} / ${scale})`, marginBottom: `calc(${HEIGHT} * ${1 - 1 / scale})`, transform: `scale(${scale})` }) }}
            title={change ? "Your store with this change" : "Your store"}
            src={address}
            sandbox="allow-scripts allow-same-origin allow-forms"
            referrerPolicy="no-referrer"
          />
        )}
      </div>
    </div>
  );
}
