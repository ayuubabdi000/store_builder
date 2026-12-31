"use client";

import { ask } from "@/lib/ask";
import { useEffect, useRef, useState, type ComponentProps } from "react";
import { AddPhotos } from "@/components/AddPhotos";
import { Price, usePrice } from "@/components/Prices";
import type { ApiError, ImagePlace } from "@/lib/api";
import { Picture } from "./Picture";

const MOST_MORE = 4; // after the one in use

type Props = {
  path: string;
  place: ImagePlace;
  busy: boolean;
  canMake: boolean;
  canCopy: boolean;
  ready: boolean; // the AI needs a brand
  own: Omit<ComponentProps<typeof AddPhotos>, "products">;
  act: (method: string, target: string, body?: unknown, price?: number) => Promise<ApiError | null>;
  close: () => void;
};

/** The picture in use beside the new draft, and everything the owner can do with them. */
export function PlaceEditor({ path, place, busy, canMake, canCopy, ready, own, act, close }: Props) {
  const price = usePrice();
  const [request, setRequest] = useState("");
  const [problem, setProblem] = useState("");
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const { current, draft, more } = place;
  // Those that the product shows come first, in their order.
  const earlier = [...place.earlier].sort((a, b) => (more.indexOf(a.id) + 1 || 99) - (more.indexOf(b.id) + 1 || 99));
  const product = place.kind === "product";

  const show = (pictures: string[]) => void act("PUT", `/images/more/${place.product_id}`, { pictures });
  function forward(id: string) {
    const place = more.indexOf(id);
    show([...more.slice(0, place - 1), id, more[place - 1]!, ...more.slice(place + 1)]);
  }
  const latest = draft ?? current;

  async function send(target: string, body: unknown, price?: number) {
    setProblem("");
    const failed = await act("POST", target, body, price);
    if (!failed) setRequest("");
    else if (failed.fields) setProblem(Object.values(failed.fields)[0] ?? failed.message);
  }

  function change() {
    if (request.trim().length < 3) return setProblem("Describe what should change.");
    void send(`/images/${latest?.id}/change`, { request }, price("change_image"));
  }

  async function discard(id: string, question?: string) {
    if (!question || (await ask(question))) void act("POST", `/images/${id}/discard`);
  }

  return (
    <>
      <div className="head place-title">
        <h2 ref={title} tabIndex={-1}>{place.label}</h2>
        <button type="button" className="quiet" onClick={close}>
          All pictures
        </button>
      </div>
      <div className="compare">
        <section className="product" aria-label="In use">
          <h3>In use</h3>
          <Picture path={path} place={place} image={current} full />
          {current ? (
            <div className="actions">
              <button
                type="button"
                className="quiet"
                disabled={busy}
                onClick={() =>
                  discard(current.id, "Remove this picture? A placeholder is shown instead.")
                }
              >
                Remove
              </button>
            </div>
          ) : (
            <p className="hint">Your store shows a placeholder here.</p>
          )}
        </section>
        {draft && (
          <section className="product" aria-label="New draft">
            <h3>New draft</h3>
            <Picture path={path} place={place} image={draft} full />
            <div className="actions">
              <button
                type="button"
                disabled={busy}
                onClick={() => act("POST", `/images/${draft.id}/keep`)}
              >
                Keep this one
              </button>
              <button
                type="button"
                className="quiet"
                disabled={busy}
                onClick={() => discard(draft.id)}
              >
                Discard
              </button>
            </div>
          </section>
        )}
      </div>

      {product && (
        <section className="card" aria-label="Your own photos">
          <AddPhotos {...own} products={[{ id: place.product_id!, name: place.label, number: null }]} />
        </section>
      )}

      {ready && <section className="card" aria-label="Make a picture">
        <div className="field">
          <label htmlFor="request">
            {latest ? "Describe the change" : "Describe the picture, if you like"}
          </label>
          <p id="request-hint" className="hint">
            {latest
              ? `This changes the ${draft ? "draft" : "picture in use"} and gives you a new draft. ` +
                "You can also start over with a completely new picture."
              : "Leave this empty to let Store Builder decide."}
          </p>
          <textarea
            id="request"
            rows={2}
            maxLength={500}
            placeholder={latest ? "Make the background light green…" : "Warm evening light…"}
            value={request}
            aria-invalid={Boolean(problem)}
            aria-describedby={`request-hint${problem ? " request-problem" : ""}`}
            onChange={(event) => setRequest(event.target.value)}
          />
          {problem && <p id="request-problem" className="problem">{problem}</p>}
        </div>
        <div className="actions">
          {latest && (
            <button type="button" disabled={busy || !canMake} onClick={change}>
              Change this picture
              <Price kind="change_image" />
            </button>
          )}
          <button
            type="button"
            className={latest ? "quiet" : undefined}
            disabled={busy || !canMake}
            onClick={() =>
              send("/images", { kind: place.kind, product_id: place.product_id, request }, price("create_image"))
            }
          >
            Create a new picture
            <Price kind="create_image" />
          </button>
          {place.supplier_photo && (
            <button
              type="button"
              className="quiet"
              disabled={busy || !canCopy}
              onClick={() => send("/images/supplier-photo", { product_id: place.product_id })}
            >
              Use the supplier’s photo
            </button>
          )}
        </div>
      </section>}

      {earlier.length > 0 && (
        <section aria-labelledby="earlier">
          <h2 id="earlier">{product ? "More pictures" : "Earlier pictures"}</h2>
          {product && (
            <p>
              {current
                ? "Your product can show up to 5 pictures. The one in use comes first. Choose here which others shoppers see too."
                : "Choose a picture for “In use” first. Then your product can show others too."}
            </p>
          )}
          <ul className="products">
            {earlier.map((image, index) => (
              <li key={image.id} className="product">
                <Picture path={path} place={place} image={image} />
                {product && (
                  <div className="tags">
                    {more.includes(image.id) ? (
                      <span className="tag good">Picture {more.indexOf(image.id) + 2}</span>
                    ) : (
                      <span className="tag">Not shown</span>
                    )}
                  </div>
                )}
                <div className="actions">
                  {product && current && (
                    <button
                      type="button"
                      className="quiet"
                      disabled={busy || (!more.includes(image.id) && more.length >= MOST_MORE)}
                      onClick={() =>
                        show(more.includes(image.id) ? more.filter((one) => one !== image.id) : [...more, image.id])
                      }
                    >
                      {more.includes(image.id) ? "Hide" : "Show too"}
                      <span className="hidden-label"> earlier picture {index + 1}</span>
                    </button>
                  )}
                  {more.indexOf(image.id) > 0 && (
                    <button type="button" className="quiet" disabled={busy} onClick={() => forward(image.id)}>
                      Move forward<span className="hidden-label"> earlier picture {index + 1}</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="quiet"
                    disabled={busy}
                    onClick={() => act("POST", `/images/${image.id}/keep`)}
                  >
                    {product ? "Put first" : "Use again"}<span className="hidden-label"> earlier picture {index + 1}</span>
                  </button>
                  <button
                    type="button"
                    className="quiet"
                    disabled={busy}
                    onClick={() => discard(image.id, "Delete this earlier picture?")}
                  >
                    Delete<span className="hidden-label"> earlier picture {index + 1}</span>
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
