"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { ExampleNote } from "@/components/ExampleNote";
import { LossQuestion } from "@/components/LossQuestion";
import { Notice } from "@/components/Notice";
import { Price, useCreditsOn, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { failureOf, isUnfinished, type Catalog, type Job, type Loss, type Product, type Sourcing } from "@/lib/api";
import { useStoreWork } from "@/lib/useStoreWork";
import { ProductCard } from "./ProductCard";
import { ProductForm } from "./ProductForm";
import { SizeQuestion } from "./SizeQuestion";
import { SourcingForm } from "./SourcingForm";

type Props = { path: string; /** For somebody else. Then nothing is made by the AI. */ helps: boolean; firstJob: Job | undefined; firstCatalog: Catalog; /** Only for the owner. */ sourcing: Sourcing | null; /** That were brought in, and have no name or price yet. */ photos: number };

const KINDS = ["create_store", "create_products", "create_samples", "add_product"];
const ATTENTION = "attention";
const needsAttention = (product: Product) => product.needs_size || product.notes.length > 0 || Boolean(product.costs?.changes.length);
const ASK_AGAIN = 3000;
const count = (n: number) => (n === 1 ? "1 product" : `${n} products`);

export function ProductsWork({ path, helps, firstJob, firstCatalog, sourcing, photos }: Props) {
  const { job, content: catalog, error, busy, working, act, refresh } = useStoreWork(
    path,
    "/products",
    firstJob,
    firstCatalog,
  );
  const price = usePrice();
  const byHand = useCreditsOn() || catalog.plan_confirmed;
  const [editing, setEditing] = useState<string | null>(null); // a product's ID, or "new"
  const [show, setShow] = useState("");
  const [request, setRequest] = useState("");
  const [losses, setLosses] = useState<Loss[] | null>(null); // to read before approving
  const { products } = catalog;
  const looking = products.some((product) => product.costs?.looking);
  useEffect(() => {
    if (!looking) return;
    const timer = setInterval(() => void refresh(), ASK_AGAIN);
    return () => clearInterval(timer);
  }, [looking, refresh]);
  const making = working && KINDS.includes(working.kind) ? working : null;
  const unfinished = Boolean(isUnfinished(job));
  const failure = failureOf(job, KINDS);
  const edited = products.find((product) => product.id === editing);

  if (!making && (edited || editing === "new")) {
    return (
      <>
        {error && <Notice error={error} />}
        <ProductForm
          key={`${editing}-${edited?.revision}`}
          product={edited}
          currency={catalog.currency}
          categories={catalog.categories.map((category) => category.name)}
          busy={busy}
          close={() => setEditing(null)}
          save={(body) =>
            edited
              ? act("PATCH", `/products/${edited.id}`, body)
              : act("POST", "/products", body)
          }
          allowPhoto={(confirmed) =>
            act("POST", `/products/${editing}/photo-rights`, { confirmed })
          }
        />
      </>
    );
  }

  async function approve(agreed?: number) {
    const failed = await act("POST", "/catalog/approve", { version: catalog.version, ...(agreed !== undefined && { loss_agreed: agreed }) });
    setLosses(failed?.losses ?? null);
  }

  async function suggest(event?: FormEvent) {
    event?.preventDefault();
    const failed = await act("POST", "/jobs", { kind: "create_products", request: request.trim() }, price("create_products"));
    if (!failed) setRequest("");
  }

  const groups = [...new Set(products.map((product) => product.category))];
  const chosen = products.filter((product) =>
    show === ATTENTION ? needsAttention(product) : !show || product.category === show,
  );
  // A filter can run empty when its last product is answered or removed.
  const active = chosen.length > 0 ? show : "";
  const shown = active ? chosen : products;
  const choices = [
    ["", "All products"],
    ...(products.some(needsAttention) ? [[ATTENTION, "Needs attention"]] : []),
    ...groups.map((group) => [group, group]),
  ] as [string, string][];
  // Whoever brings all products themselves is not told that the AI has found too few.
  const own = Boolean(photos) || (products.length > 0 && products.every((product) => product.source === "manual"));
  const missing = own ? [] : catalog.categories.filter((category) => category.found < category.planned);

  return (
    <>
      {products.some((product) => product.is_example) && <ExampleNote />}
      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}

      {making && (
        <section className="card" aria-labelledby="progress">
          <h2 id="progress">Working on your products</h2>
          <Progress job={making} />
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => act("POST", `/jobs/${making.id}/cancel`)}
          >
            Cancel this work
          </button>
        </section>
      )}

      {photos > 0 && !making && (
        <section className="card" aria-labelledby="photos">
          <h2 id="photos">{photos === 1 ? "1 photo waits" : `${photos} photos wait`} for a name and a price</h2>
          <p>{helps ? "" : "The AI can suggest the names, if you want. "}The price is always yours.</p>
          <p><Link className="pill" href={`${path}/own/products`}>Name them now</Link></p>
        </section>
      )}

      {!catalog.plan_confirmed && (
        <p>
          <Link href={`${path}/generate`}>Confirm your business plan</Link>
          {byHand ? " to let the AI find products. You can add your own now." : products.length > 0 ? " to change your products." : " first."}
        </p>
      )}

      {byHand && !making && products.length === 0 && (
        <div className="finish">
          {!helps && catalog.plan_confirmed && (
            <>
              <button type="button" className={photos > 0 ? "quiet" : undefined} disabled={busy || unfinished} onClick={() => suggest()}>
                {failure ? "Try again" : "Find my products"}
                <Price kind="create_products" />
              </button>
              <Link className="pill light" href={`${path}/products/search`}>Search myself</Link>
            </>
          )}
          <Link className="pill light" href={`${path}/products/table`}>Bring in a table</Link>
          <button type="button" className="quiet" disabled={busy} onClick={() => setEditing("new")}>
            Add a product
          </button>
        </div>
      )}

      <div role="status">
        {catalog.approved && !making && (
          <p className="success">
            <strong>{helps ? "The products" : "Your products"} are approved.</strong> Next, you can{" "}
            <Link href={`${path}/images`}>add pictures</Link>
            {!helps && <> or <Link href={`${path}/preview`}>go to your store</Link></>}.
          </p>
        )}
      </div>

      {products.length > 0 && !making && (
        <>
          <div className="products-bar">
            <div>
              <h2>{count(products.length)}</h2>
              {!catalog.approved && (
                <p id="approve-hint" className="hint">
                  {catalog.blocked_by.join(" ") ||
                    (catalog.retiring > 0
                      ? `Approving replaces ${count(catalog.retiring)} from your earlier set.`
                      : "You can still change them after this.")}
                </p>
              )}
            </div>
            {!helps && <Link className="pill light" href={`${path}/products/search`}>Find more products</Link>}
            <Link className="pill light" href={`${path}/products/table`}>Bring in a table</Link>
            <Link className="pill light" href={`${path}/images`}>Add your photos</Link>
            <Link className="pill light" href={`${path}/own/products`}>New products from photos</Link>
            <button type="button" className="quiet" disabled={busy} onClick={() => setEditing("new")}>
              Add a product
            </button>
            {!catalog.approved && (
              <button
                type="button"
                disabled={busy || catalog.blocked_by.length > 0}
                aria-describedby="approve-hint"
                onClick={() => approve()}
              >
                {busy ? "One moment…" : `Approve ${count(catalog.waiting)}`}
              </button>
            )}
          </div>
          {losses && !catalog.approved && <LossQuestion losses={losses} busy={busy} agree={approve} back={() => setLosses(null)} />}
          {sourcing && <SourcingForm path={path} currency={catalog.currency} first={sourcing} refresh={refresh} />}
          {catalog.questions.map((question) => (
            <SizeQuestion
              key={question.category}
              question={question}
              busy={busy}
              send={(body) => act("POST", "/products/sizes", body)}
            />
          ))}

          <div className="chips" role="group" aria-label="Show">
            {choices.map(([value, name]) => (
              <button
                key={value}
                type="button"
                className="choice"
                aria-pressed={active === value}
                onClick={() => setShow(value)}
              >
                {name}
              </button>
            ))}
          </div>
          <p className="hint">
            Prices are suggestions. {helps ? "They leave out returns." : "What you earn leaves out returns, and what a payment costs you."}
          </p>
          <ul className="products">
            {shown.map((product) => (
              <ProductCard
                key={product.id}
                path={path}
                product={product}
                replacing={catalog.retiring > 0}
                busy={busy}
                edit={() => setEditing(product.id)}
                remove={() => act("DELETE", `/products/${product.id}`)}
                act={act}
                helps={helps}
                currencies={sourcing?.currencies ?? []}
              />
            ))}
          </ul>
        </>
      )}

      {!helps && catalog.plan_confirmed && !making && missing.length > 0 && (
        <section className="card" aria-labelledby="missing">
          <h2 id="missing">Still missing</h2>
          <ul className="plain">
            {missing.map(({ name, planned, found }) => (
              <li key={name}>{name}: {found} of {planned}</li>
            ))}
          </ul>
          <p className="hint">
            You can go on without them, search again, or fill the gaps with samples to replace later.
          </p>
          <button
            type="button"
            className="quiet"
            disabled={busy || unfinished}
            onClick={() => act("POST", "/jobs", { kind: "create_samples" }, price("create_samples"))}
          >
            Fill the gaps with samples
            <Price kind="create_samples" />
          </button>
        </section>
      )}

      {!helps && catalog.plan_confirmed && products.length > 0 && !unfinished && (
        <form className="card suggest" onSubmit={suggest}>
          <div className="field">
            <label htmlFor="request">Suggest other products</label>
            <p id="request-hint" className="hint">
              Say what should be different, or leave this empty. Suggestions that you have not
              approved are replaced. Approved products stay until you approve the new ones.
            </p>
            <textarea
              id="request"
              rows={2}
              maxLength={500}
              placeholder="Smaller gifts, in natural colors…"
              aria-describedby="request-hint"
              value={request}
              onChange={(event) => setRequest(event.target.value)}
            />
          </div>
          <button type="submit" className="quiet" disabled={busy}>
            Suggest other products
            <Price kind="create_products" />
          </button>
        </form>
      )}
    </>
  );
}
