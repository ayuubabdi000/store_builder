"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ExampleNote } from "@/components/ExampleNote";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { Photo } from "@/components/Photo";
import { Price, usePrice } from "@/components/Prices";
import { Progress } from "@/components/Progress";
import { RatesNote } from "@/components/RatesNote";
import { SupplierFacts } from "@/components/SupplierFacts";
import { failureOf, isUnfinished, type Job, type ProductSearch, type SearchResult } from "@/lib/api";
import { minor, money } from "@/lib/money";
import { useStoreWork } from "@/lib/useStoreWork";

type Props = {
  path: string;
  currency: string;
  categories: string[];
  firstJob: Job | undefined;
  firstSearch: ProductSearch;
};

const KINDS = ["search_products", "add_product"];
const places = { alibaba: "Alibaba", "1688": "1688" };

export function SearchWork({ path, currency, categories, firstJob, firstSearch }: Props) {
  const { job, content, error, busy, working, act } = useStoreWork(
    path,
    "/product-searches",
    firstJob,
    firstSearch,
  );
  const priceOf = usePrice();
  const [byPhoto, setByPhoto] = useState(false);
  const [words, setWords] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [place, setPlace] = useState("");
  const [price, setPrice] = useState("");
  const [quantity, setQuantity] = useState("");
  const [verified, setVerified] = useState(false);
  const [ready, setReady] = useState(false);
  const [category, setCategory] = useState(categories[0] ?? "");
  const [problems, setProblems] = useState<Record<string, string>>({});
  const { latest, photo_search } = content;
  const unfinished = Boolean(isUnfinished(job));
  const failure = failureOf(job, KINDS);
  const never1688 = place === "1688"; // it says neither of the two
  const searchFailed = latest?.status === "failed" || latest?.status === "cancelled";

  async function search(event: FormEvent) {
    event.preventDefault();
    const wrong: Record<string, string> = {};
    if (byPhoto && !photo) wrong.photo = "Choose a photo first.";
    if (!byPhoto && words.trim().length < 2) wrong.words = "Write what you are looking for.";
    if (price.trim() && !(minor(price) > 0)) wrong.price = "Enter a price, like 12.50.";
    if (quantity.trim() && !/^[1-9]\d{0,4}$/.test(quantity.trim())) {
      wrong.quantity = "Enter a whole number.";
    }
    setProblems(wrong);
    if (Object.keys(wrong).length > 0) return;
    const filters = {
      ...(place && { marketplaces: place }),
      ...(price.trim() && { highest_price_minor: minor(price) }),
      ...(quantity.trim() && { max_quantity: Number(quantity) }),
      ...(verified && !never1688 && { only_verified: true }),
      ...(ready && !never1688 && { only_ready: true }),
    };
    const query = new URLSearchParams(
      Object.entries(filters).map(([key, value]) => [key, String(value)]),
    );
    const failed = byPhoto
      ? await act("POST", `/product-searches/photo?${query}`, photo, priceOf("search_products"))
      : await act("POST", "/product-searches", {
          ...filters,
          ...(place && { marketplaces: [place] }),
          words,
        }, priceOf("search_products"));
    setProblems(failed?.fields ?? {});
  }

  function filter(key: string, label: string, value: string, change: (value: string) => void, mode: "decimal" | "numeric") {
    return (
      <div className="field">
        <label htmlFor={key}>{label}</label>
        <input
          id={key}
          autoComplete="off"
          inputMode={mode}
          maxLength={9}
          value={value}
          aria-invalid={Boolean(problems[key])}
          aria-describedby={problems[key] ? `${key}-problem` : undefined}
          onChange={(event) => change(event.target.value)}
        />
        {problems[key] && <p id={`${key}-problem`} className="problem">{problems[key]}</p>}
      </div>
    );
  }

  const add = ({ marketplace, listing_id }: SearchResult) =>
    act("POST", `/product-searches/${latest?.id}/add`, { marketplace, listing_id, category }, priceOf("add_product"));

  return (
    <>
      {latest?.is_example && <ExampleNote />}
      <form className="card search" onSubmit={search} noValidate>
        <div className="actions" role="group" aria-label="How to search">
          <button type="button" className="choice" aria-pressed={!byPhoto} onClick={() => setByPhoto(false)}>
            Use words
          </button>
          <button type="button" className="choice" aria-pressed={byPhoto} onClick={() => setByPhoto(true)}>
            Use a photo
          </button>
        </div>
        {!byPhoto ? (
          <div className="field">
            <label htmlFor="words">What are you looking for?</label>
            <p id="words-hint" className="hint">English words work best, such as “beeswax candle”.</p>
            <input
              id="words"
              autoComplete="off"
              maxLength={100}
              value={words}
              aria-invalid={Boolean(problems.words)}
              aria-describedby={`words-hint${problems.words ? " words-problem" : ""}`}
              onChange={(event) => setWords(event.target.value)}
            />
            {problems.words && <p id="words-problem" className="problem">{problems.words}</p>}
          </div>
        ) : photo_search ? (
          <div className="field">
            <label htmlFor="photo">Photo of a similar product</label>
            <p id="photo-hint" className="hint">
              A JPEG, PNG, or WebP of at most 10 MB. Your photo is shared with an outside search
              service. We delete our copy after 24 hours.
            </p>
            <input
              id="photo"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              aria-invalid={Boolean(problems.photo)}
              aria-describedby={`photo-hint${problems.photo ? " photo-problem" : ""}`}
              onChange={(event) => setPhoto(event.target.files?.[0] ?? null)}
            />
            {problems.photo && <p id="photo-problem" className="problem">{problems.photo}</p>}
          </div>
        ) : (
          <p>Searching with a photo is not available right now. You can search with words.</p>
        )}
        <div className="pair filters">
          <div className="field">
            <label htmlFor="place">Marketplace</label>
            <select id="place" value={place} onChange={(event) => setPlace(event.target.value)}>
              <option value="">Alibaba and 1688</option>
              <option value="alibaba">Alibaba</option>
              <option value="1688">1688</option>
            </select>
          </div>
          {filter("price", `Supplier’s price up to (${currency})`, price, setPrice, "decimal")}
          {filter("quantity", "Smallest order up to", quantity, setQuantity, "numeric")}
          <button type="submit" disabled={busy || unfinished || (byPhoto && !photo_search)}>
            <Icon name="search" /> Search
            <Price kind="search_products" />
          </button>
        </div>
        <fieldset className="checks" disabled={never1688} aria-describedby="only-hint">
          <legend>Only show</legend>
          <label className="check"><input type="checkbox" checked={verified && !never1688} onChange={(event) => setVerified(event.target.checked)} /> Verified suppliers</label>
          <label className="check"><input type="checkbox" checked={ready && !never1688} onChange={(event) => setReady(event.target.checked)} /> Products that are ready to ship</label>
          <p id="only-hint" className="hint">Only Alibaba says this. If you choose one of them, 1688 is not searched.</p>
        </fieldset>
      </form>

      {error && <Notice error={error} />}
      {failure && <Notice error={failure} />}
      {working && (
        <section className="card" aria-label="Progress">
          <Progress job={working} />
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => act("POST", `/jobs/${working.id}/cancel`)}
          >
            Cancel this work
          </button>
        </section>
      )}

      {latest?.status === "succeeded" && latest.results.length === 0 && (
        <p className="card" role="status">
          <span>
            <strong>Nothing was found.</strong> Try fewer or simpler words, a higher price, or a
            larger first order.{latest.not_searched.length > 0 && " You can also search without “Only show”, and then 1688 is searched too."}
          </span>
        </p>
      )}
      {latest && !searchFailed && latest.results.length > 0 && (
        <section aria-labelledby="results">
          <div className="products-bar">
            <h2 id="results">
              {latest.by_photo ? "Products like your photo" : `Results for “${latest.words}”`}
            </h2>
            <div className="field">
              <label htmlFor="category">Add to category</label>
              <select id="category" value={category} onChange={(event) => setCategory(event.target.value)}>
                {categories.map((name) => <option key={name}>{name}</option>)}
              </select>
            </div>
          </div>
          <p className="hint">
            The best come first: how well they fit your search, and what is known about the supplier. The marketplaces say these
            things, and <strong>we have not checked them</strong>. Only you see them.
            {latest.not_searched.length > 0 && " 1688 was not searched, because it does not say what you asked for."}
          </p>
          <RatesNote day={latest.rates_day} />
          <ul className="products finds">
            {latest.results.map((result) => (
              <li key={`${result.marketplace}/${result.listing_id}`} className="product">
                <Photo url={result.photo_url} name={result.title} />
                <div className="find">
                  <div className="tags"><span className="tag">{places[result.marketplace]}</span></div>
                  <h3>{result.title}</h3>
                  <p>
                    <strong>{money(result.cost_minor)} {result.cost_currency}</strong>
                    {result.cost_in_store_currency !== null && result.cost_currency !== latest.currency && (
                      <span className="hint"> · about {money(result.cost_in_store_currency)} {latest.currency}</span>
                    )}
                  </p>
                  {result.suggested_price_minor !== null && (
                    <p className="hint">
                      You could sell it for {money(result.suggested_price_minor)} {latest.currency}
                    </p>
                  )}
                  <p className="hint">Smallest order: {result.min_quantity ?? "not listed"}</p>
                  <p className="hint">Supplier: {result.supplier_name ?? "not listed"}</p>
                  <SupplierFacts facts={result.facts} />
                  {result.url && (
                    <a href={result.url} target="_blank" rel="noreferrer">See the listing</a>
                  )}
                </div>
                <div className="actions">
                  <button type="button" className="quiet" disabled={busy || unfinished || result.added} onClick={() => add(result)}>
                    {result.added ? "Added" : "Add to my products"}
                    <span className="hidden-label"> {result.title}</span>
                    {!result.added && <Price kind="add_product" />}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="finish" role="status">
        {latest?.results.some((result) => result.added) && (
          <span>Added products wait for you on <Link href={`${path}/products`}>your products page</Link>.</span>
        )}
      </p>
    </>
  );
}
