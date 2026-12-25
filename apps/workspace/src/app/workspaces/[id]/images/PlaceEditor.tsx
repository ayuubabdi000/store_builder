"use client";

import { useEffect, useRef, useState } from "react";
import type { ApiError, ImagePlace } from "@/lib/api";
import { Picture } from "./Picture";

type Props = {
  path: string;
  place: ImagePlace;
  busy: boolean;
  canMake: boolean;
  canCopy: boolean;
  act: (method: string, target: string, body?: unknown) => Promise<ApiError | null>;
  close: () => void;
};

/** The picture in use beside the new draft, and everything the owner can do with them. */
export function PlaceEditor({ path, place, busy, canMake, canCopy, act, close }: Props) {
  const [request, setRequest] = useState("");
  const [problem, setProblem] = useState("");
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const { current, draft, earlier } = place;
  const latest = draft ?? current;

  async function send(target: string, body: unknown) {
    setProblem("");
    const failed = await act("POST", target, body);
    if (!failed) setRequest("");
    else if (failed.fields) setProblem(Object.values(failed.fields)[0] ?? failed.message);
  }

  function change() {
    if (request.trim().length < 3) return setProblem("Describe what should change.");
    void send(`/images/${latest?.id}/change`, { request });
  }

  function discard(id: string, question?: string) {
    if (!question || confirm(question)) void act("POST", `/images/${id}/discard`);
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
          <Picture path={path} place={place} image={current} />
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
            <Picture path={path} place={place} image={draft} />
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

      <section className="card" aria-label="Make a picture">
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
            </button>
          )}
          <button
            type="button"
            className={latest ? "quiet" : undefined}
            disabled={busy || !canMake}
            onClick={() =>
              send("/images", { kind: place.kind, product_id: place.product_id, request })
            }
          >
            Create a new picture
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
      </section>

      {earlier.length > 0 && (
        <section aria-labelledby="earlier">
          <h2 id="earlier">Earlier pictures</h2>
          <ul className="products">
            {earlier.map((image, index) => (
              <li key={image.id} className="product">
                <Picture path={path} place={place} image={image} />
                <div className="actions">
                  <button
                    type="button"
                    className="quiet"
                    disabled={busy}
                    onClick={() => act("POST", `/images/${image.id}/keep`)}
                  >
                    Use again<span className="hidden-label"> earlier picture {index + 1}</span>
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
