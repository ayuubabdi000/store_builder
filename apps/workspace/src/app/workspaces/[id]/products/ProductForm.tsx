"use client";

import { ask } from "@/lib/ask";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { LossQuestion } from "@/components/LossQuestion";
import { Photo } from "@/components/Photo";
import { SupplierFacts } from "@/components/SupplierFacts";
import type { ApiError, Availability, Loss, Product } from "@/lib/api";
import { minor, money, priced } from "@/lib/money";

type Act = Promise<ApiError | null>;
type Props = {
  product: Product | undefined; // none when a new one is added
  currency: string;
  categories: string[];
  busy: boolean;
  close: () => void;
  save: (body: unknown) => Act;
  allowPhoto: (confirmed: boolean) => Act;
};

const MOST_VERSIONS = 50;
const NOT_SOLD = "not_sold";
type Version = { price: string; state: Availability | typeof NOT_SOLD };
type OptionRow = { key: number; name: string; values: string };
type FactRow = { key: number; name: string; value: string };

const list = (text: string) => [...new Set(text.split(",").map((v) => v.trim()).filter(Boolean))];
const idOf = (values: string[]) => JSON.stringify(values);

export function ProductForm({ product, currency, categories, busy, close, save, allowPhoto }: Props) {
  const form = useRef<HTMLFormElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const nextKey = useRef(1000);
  const [text, setText] = useState({
    name: product?.name ?? "",
    description: product?.description ?? "",
    category: product?.category ?? categories[0] ?? "",
    price: product ? money(product.price_minor) : "",
  });
  const [available, setAvailable] = useState(product?.availability !== "unavailable");
  const [taxFree, setTaxFree] = useState(product?.tax_free ?? false);
  const [facts, setFacts] = useState<FactRow[]>(
    () => product?.attributes.map((fact, key) => ({ key, ...fact })) ?? [],
  );
  const [options, setOptions] = useState<OptionRow[]>(
    () => product?.options.map(({ name, values }, key) => ({ key, name, values: values.join(", ") })) ?? [],
  );
  // What was set for a mix of choices. Everything else follows the main price.
  const [versions, setVersions] = useState<Record<string, Version>>(() => {
    const names = product?.options.map((option) => option.name) ?? [];
    return Object.fromEntries(
      (product?.variants ?? []).map((variant) => [
        idOf(names.map((name) => variant.choices[name] ?? "")),
        { price: money(variant.price_minor), state: variant.availability },
      ]),
    );
  });
  const [changed, setChanged] = useState(false);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [losses, setLosses] = useState<Loss[] | null>(null);
  const found = product?.private;

  useEffect(() => title.current?.focus(), []);
  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [problems]);
  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  const filled = options.filter((option) => list(option.values).length > 0);
  const total = filled.reduce((n, option) => n * list(option.values).length, filled.length ? 1 : 0);
  const mixes =
    total > 200
      ? []
      : filled.reduce<string[][]>(
          (all, option) => all.flatMap((mix) => list(option.values).map((value) => [...mix, value])),
          filled.length ? [[]] : [],
        );
  const original = product?.options.map((option) => option.values) ?? [];
  function versionOf(mix: string[]): Version {
    const saved = versions[idOf(mix)];
    if (saved) return saved;
    // The supplier lists these choices, but not together.
    const unlisted =
      mix.length === original.length && mix.every((value, i) => original[i]?.includes(value));
    return { price: text.price, state: unlisted ? NOT_SOLD : "available" };
  }
  function setVersion(mix: string[], change: Partial<Version>) {
    setChanged(true);
    setVersions({ ...versions, [idOf(mix)]: { ...versionOf(mix), ...change } });
  }

  function check(): Record<string, string> {
    const wrong: Record<string, string> = {};
    for (const key of ["name", "description", "category"] as const) {
      if (!text[key].trim()) wrong[key] = "This cannot be empty.";
    }
    if (!(minor(text.price) > 0)) wrong.price = "Enter a price, like 12.50.";
    for (const fact of facts) {
      if (!fact.name.trim() !== !fact.value.trim()) wrong[`fact-${fact.key}`] = "Fill in both, or neither.";
    }
    const names = options.map((option) => option.name.trim().toLowerCase());
    options.forEach((option, i) => {
      if (!option.name.trim()) wrong[`option-${option.key}`] = "Give this option a name, like Size.";
      else if (names.indexOf(option.name.trim().toLowerCase()) !== i) wrong[`option-${option.key}`] = "Use this name only once.";
      if (list(option.values).length === 0) wrong[`values-${option.key}`] = "Add at least one choice.";
      if (list(option.values).some((value) => value.length > 60)) wrong[`values-${option.key}`] = "Shorten these.";
    });
    const sold = mixes.filter((mix) => versionOf(mix).state !== NOT_SOLD);
    if (options.length > 0 && filled.length === options.length) {
      if (total > 200 || sold.length > MOST_VERSIONS) {
        wrong.versions = `Use at most ${MOST_VERSIONS} versions. Remove some choices, or set some to “Not sold”.`;
      } else if (sold.length === 0) wrong.versions = "Sell at least one version.";
    }
    for (const mix of sold) {
      if (!(minor(versionOf(mix).price) > 0)) wrong[`price-${idOf(mix)}`] = "Enter a price, like 12.50.";
    }
    return wrong;
  }

  async function submit(agreed?: number) {
    const wrong = check();
    setProblems(wrong);
    if (Object.keys(wrong).length > 0) return;
    const names = options.map((option) => option.name.trim());
    const failed = await save({
      ...(product && { revision: product.revision }),
      ...(agreed !== undefined && { loss_agreed: agreed }),
      name: text.name,
      description: text.description,
      category: text.category,
      price_minor: minor(text.price),
      availability: available ? "available" : "unavailable",
      tax_free: taxFree,
      attributes: facts.filter((fact) => fact.name.trim()).map(({ name, value }) => ({ name, value })),
      options: options.map((option) => ({ name: option.name.trim(), values: list(option.values) })),
      variants: mixes.flatMap((mix) => {
        const { price, state } = versionOf(mix);
        if (state === NOT_SOLD) return [];
        const choices = Object.fromEntries(names.map((name, i) => [name, mix[i]]));
        return [{ choices, price_minor: minor(price), availability: state }];
      }),
    });
    setLosses(failed?.losses ?? null);
    if (!failed) close();
    else if (failed.fields) {
      const known: Record<string, string> = { price_minor: "price" };
      setProblems(
        Object.fromEntries(
          Object.entries(failed.fields).map(([key, problem]) => {
            const name = known[key] ?? key;
            return [name in text ? name : "form", problem];
          }),
        ),
      );
    }
  }

  function send(event: FormEvent) {
    event.preventDefault();
    void submit();
  }

  async function leave() {
    if (!changed || (await ask("Leave without saving your changes?", "Yes, leave", "Stay here"))) close();
  }

  function problemOf(key: string, id: string) {
    return problems[key] ? <p id={id} className="problem">{problems[key]}</p> : null;
  }

  function field(key: keyof typeof text, label: string, max: number, rows = 0, hint = "") {
    const id = `product-${key}`;
    const shared = {
      id,
      maxLength: max,
      value: text[key],
      "aria-invalid": Boolean(problems[key]),
      "aria-describedby":
        [hint && `${id}-hint`, problems[key] && `${id}-problem`].filter(Boolean).join(" ") || undefined,
      onChange: (event: { target: { value: string } }) => {
        setChanged(true);
        setText({ ...text, [key]: event.target.value });
      },
    };
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        {hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
        {rows ? (
          <textarea rows={rows} {...shared} />
        ) : (
          <input
            autoComplete="off"
            list={key === "category" ? "categories" : undefined}
            inputMode={key === "price" ? "decimal" : undefined}
            {...shared}
          />
        )}
        {problemOf(key, `${id}-problem`)}
      </div>
    );
  }

  /** One input of a repeated row. */
  function cell(id: string, label: string, value: string, change: (value: string) => void, max: number, problem = "") {
    return (
      <div className="field">
        <label htmlFor={id}>{label}</label>
        <input
          id={id}
          autoComplete="off"
          maxLength={max}
          value={value}
          aria-invalid={Boolean(problem)}
          aria-describedby={problem ? `${id}-problem` : undefined}
          onChange={(event) => {
            setChanged(true);
            change(event.target.value);
          }}
        />
        {problem && <p id={`${id}-problem`} className="problem">{problem}</p>}
      </div>
    );
  }

  const setFact = (key: number, change: Partial<FactRow>) =>
    setFacts(facts.map((fact) => (fact.key === key ? { ...fact, ...change } : fact)));
  const setOption = (key: number, change: Partial<OptionRow>) =>
    setOptions(options.map((option) => (option.key === key ? { ...option, ...change } : option)));

  return (
    <form ref={form} className="product-form" onSubmit={send} noValidate>
      <div className="head">
        <h2 className="big" ref={title} tabIndex={-1}>
          {product ? `Edit ${product.name}` : "Add a product"}
        </h2>
        <button type="button" className="quiet" onClick={leave}>Back to products</button>
      </div>
      <datalist id="categories">
        {categories.map((name) => <option key={name} value={name} />)}
      </datalist>

      <div className="editor">
        <div className="editor-main">
          <section className="card">
            {field("name", "Name", 120)}
            {field("description", "Description", 2000, 5)}
            <div className="pair">
              {field("category", "Category", 60)}
              {field("price", `Price (${currency})`, 9)}
            </div>
            <label className="check">
              <input
                type="checkbox"
                checked={available}
                onChange={(event) => {
                  setChanged(true);
                  setAvailable(event.target.checked);
                }}
              />
              Available to order
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={taxFree}
                onChange={(event) => {
                  setChanged(true);
                  setTaxFree(event.target.checked);
                }}
              />
              Without tax on receipts
            </label>
          </section>

          <section className="card">
            <div className="field">
              <h3>Details</h3>
              <p className="hint">Facts such as material and fit. Leave out what you do not know.</p>
            </div>
            {facts.map((fact, i) => (
              <div key={fact.key} className="row">
                {cell(`fact-${fact.key}`, "Detail", fact.name, (name) => setFact(fact.key, { name }), 60, problems[`fact-${fact.key}`])}
                {cell(`fact-value-${fact.key}`, "Value", fact.value, (value) => setFact(fact.key, { value }), 200)}
                <button
                  type="button"
                  className="quiet"
                  onClick={() => {
                    setChanged(true);
                    setFacts(facts.filter((other) => other !== fact));
                  }}
                >
                  Remove<span className="hidden-label"> detail {i + 1}</span>
                </button>
              </div>
            ))}
            {facts.length < 20 && (
              <button
                type="button"
                className="quiet"
                onClick={() => setFacts([...facts, { key: nextKey.current++, name: "", value: "" }])}
              >
                Add a detail
              </button>
            )}
          </section>

          <section className="card">
            <div className="field">
              <h3>Options</h3>
              <p className="hint">What a shopper chooses, such as Size or Color. Separate the choices with commas.</p>
            </div>
            {options.map((option, i) => (
              <div key={option.key} className="row">
                {cell(`option-${option.key}`, "Option", option.name, (name) => setOption(option.key, { name }), 60, problems[`option-${option.key}`])}
                {cell(`values-${option.key}`, "Choices", option.values, (values) => setOption(option.key, { values }), 1000, problems[`values-${option.key}`])}
                <button
                  type="button"
                  className="quiet"
                  onClick={() => {
                    setChanged(true);
                    setOptions(options.filter((other) => other !== option));
                  }}
                >
                  Remove<span className="hidden-label"> option {i + 1}</span>
                </button>
              </div>
            ))}
            {options.length < 3 && (
              <button
                type="button"
                className="quiet"
                onClick={() => {
                  setChanged(true);
                  const name = options.length === 0 && product?.needs_size ? "Size" : "";
                  setOptions([...options, { key: nextKey.current++, name, values: "" }]);
                }}
              >
                Add an option
              </button>
            )}
            {mixes.length > 0 && (
              <fieldset className="versions">
                <legend>Versions and prices</legend>
                {mixes.map((mix) => {
                  const id = idOf(mix);
                  const version = versionOf(mix);
                  const name = mix.join(", ");
                  return (
                    <div key={id} className="version">
                      <span>{name}</span>
                      <input
                        aria-label={`Price of ${name}`}
                        inputMode="decimal"
                        maxLength={9}
                        value={version.price}
                        disabled={version.state === NOT_SOLD}
                        aria-invalid={Boolean(problems[`price-${id}`])}
                        onChange={(event) => setVersion(mix, { price: event.target.value })}
                      />
                      <select
                        aria-label={`Availability of ${name}`}
                        value={version.state}
                        onChange={(event) =>
                          setVersion(mix, { state: event.target.value as Version["state"] })
                        }
                      >
                        <option value="available">Available</option>
                        <option value="unavailable">Not available now</option>
                        <option value={NOT_SOLD}>Not sold</option>
                      </select>
                      {problems[`price-${id}`] && <p className="problem">{problems[`price-${id}`]}</p>}
                    </div>
                  );
                })}
              </fieldset>
            )}
            {problems.versions && <p className="problem" role="alert">{problems.versions}</p>}
          </section>
        </div>

        {found && ("marketplace" in found || found.photo_url) && (
          <section className="card private">
            <div className="field">
              <h3>{"marketplace" in found ? "Only you can see this" : "Photo of the supplier"}</h3>
              {"marketplace" in found && <p className="hint">Check the price, sizes, and quality with the supplier before you sell.</p>}
            </div>
            {"marketplace" in found && (
              <>
                <dl>
                  <dt>Marketplace</dt>
                  <dd>{found.marketplace === "alibaba" ? "Alibaba" : "1688"}</dd>
                  <dt>Supplier</dt>
                  <dd>{found.supplier_name ?? "Not listed"}</dd>
                  <dt>Supplier’s price</dt>
                  <dd>{priced(found.cost_minor, found.cost_currency)}</dd>
                  <dt>Smallest order</dt>
                  <dd>{found.min_quantity ?? "Not listed"}</dd>
                </dl>
                {found.reason && <p>Why this one: {found.reason}</p>}
                <SupplierFacts facts={found.facts} />
                <p className="hint">The marketplace says this about the supplier. We have not checked it.</p>
                {found.url && <a href={found.url} target="_blank" rel="noreferrer">See the supplier’s listing</a>}
              </>
            )}
            {found.photo_url && (
              <>
                <Photo url={found.photo_url} name={text.name} />
                <label className="check">
                  <input
                    type="checkbox"
                    checked={found.photo_rights_confirmed}
                    disabled={busy}
                    onChange={(event) => void allowPhoto(event.target.checked)}
                  />
                  I confirm that I may use this photo
                </label>
                <p className="hint">
                  Without this, shoppers never see the photo. With it, you can use the photo on your
                  store’s Pictures page. Taking it back removes the photo from your store.
                </p>
              </>
            )}
          </section>
        )}

      </div>

      {problems.form && <p className="problem" role="alert">{problems.form}</p>}
      {losses && <LossQuestion losses={losses} busy={busy} agree={submit} back={() => setLosses(null)} />}
      <div className="finish end">
        <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save product"}</button>
        <button type="button" className="quiet" onClick={leave}>Cancel</button>
        {product?.approved && (
          <p className="hint">This product is approved, so changes count at once.</p>
        )}
      </div>
    </form>
  );
}
