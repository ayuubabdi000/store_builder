"use client";

import { useEffect, useRef, useState } from "react";
import { ProductPicture } from "@/components/Picture";
import { picturesOf, type Product } from "@/lib/catalog";
import { t } from "@/lib/text";

const STEP = 12; // pictures that are on the page at first, and that come with each look further

/** All pictures of a product. They move by touch, and a press enlarges them. */
export function Gallery({ product }: { product: Product }) {
  const pictures = picturesOf(product);
  const [shown, setShown] = useState(0);
  const [there, setThere] = useState(STEP);
  const strip = useRef<HTMLDivElement>(null);
  const large = useRef<HTMLDialogElement>(null);
  const small = useRef<HTMLDivElement>(null);
  const last = useRef(0);
  useEffect(() => {
    last.current = shown;
    // The small one of this picture stays in sight, without moving the page itself.
    const row = small.current;
    const one = row?.children[shown];
    if (row && one instanceof HTMLElement) row.scrollTo({ left: one.offsetLeft - row.offsetLeft - (row.clientWidth - one.clientWidth) / 2 });
  }, [shown]);
  useEffect(() => {
    // A phone that is turned keeps its picture.
    const list = strip.current;
    if (!list) return;
    const sizes = new ResizeObserver(() => list.scrollTo({ left: last.current * list.clientWidth, behavior: "instant" }));
    sizes.observe(list);
    return () => sizes.disconnect();
  }, []);
  const [first] = pictures;
  if (!first) return null;
  if (first.kind === "placeholder") return <ProductPicture product={product} />;

  function show(index: number) {
    setShown(index);
    const list = strip.current;
    list?.scrollTo({ left: index * list.clientWidth });
  }

  function seen(index: number) {
    setShown(index);
    if (index > there - 3) setThere(there + STEP); // before somebody comes to the end
  }

  const here = pictures[shown] ?? first;
  const ready = pictures.slice(0, there);
  const left = pictures.length - ready.length;
  return (
    <div className="gallery">
      <div
        className="strip"
        ref={strip}
        onScroll={({ currentTarget: list }) => seen(Math.round(list.scrollLeft / Math.max(1, list.clientWidth)))}
      >
        {ready.map((image, index) => (
          <button
            key={image.ref}
            type="button"
            tabIndex={index === shown ? 0 : -1}
            aria-label={`${t.enlarge}: ${image.alt}, ${t.picture(index + 1, pictures.length)}`}
            onClick={() => large.current?.showModal()}
          >
            <ProductPicture product={{ image }} first={index === 0} later={index > 0} />
          </button>
        ))}
      </div>
      {pictures.length > 1 && (
        <div className="thumbs" ref={small} role="group" aria-label={t.pictures}>
          {ready.map((image, index) => (
            <button
              key={image.ref}
              type="button"
              aria-label={t.picture(index + 1, pictures.length)}
              aria-current={index === shown}
              onClick={() => show(index)}
            >
              <ProductPicture product={{ image }} place="tiny" named later />
            </button>
          ))}
          {left > 0 && (
            <button type="button" className="rest" aria-label={t.morePictures(Math.min(STEP, left))} onClick={() => setThere(there + STEP)}>
              +{left}
            </button>
          )}
        </div>
      )}
      <dialog className="large" ref={large} aria-label={here.alt} onClick={() => large.current?.close()}>
        <button type="button" className="button">
          {t.close}
        </button>
        <ProductPicture product={{ image: here }} place="full" later />
      </dialog>
    </div>
  );
}
