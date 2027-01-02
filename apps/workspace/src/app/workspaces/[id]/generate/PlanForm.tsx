"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import type { ApiError, BusinessPlan, Category } from "@/lib/api";
import { Composer } from "@/components/Composer";
import { minor, money, priced } from "@/lib/money";

type Act = Promise<ApiError | null>;
type Props = {
  plan: BusinessPlan;
  photos: number;
  busy: boolean;
  brandPage: string;
  canAskForChange: boolean;
  save: (body: unknown) => Act;
  confirm: () => Act;
  askForChange: (request: string) => Act;
  children: ReactNode;
};

/** Numbers and lists are edited as text, and checked when the plan is saved. */
type Row = { key: number; name: string; count: string; low: string; high: string; features: string; terms: string };

const list = (text: string) => text.split(",").map((part) => part.trim()).filter(Boolean);
const wholeNumber = (text: string) => (/^\d{1,6}$/.test(text.trim()) ? Number(text) : NaN);

function toRow(category: Category, key: number): Row {
  return {
    key,
    name: category.name,
    count: String(category.count),
    low: money(category.price_low_minor),
    high: money(category.price_high_minor),
    features: category.features.join(", "),
    terms: category.search_terms.join(", "),
  };
}

export function PlanForm({ plan, photos, busy, brandPage, canAskForChange, save, confirm, askForChange, children }: Props) {
  const form = useRef<HTMLFormElement>(null);
  const nextKey = useRef(plan.plan.categories.length);
  const [about, setAbout] = useState({
    name: plan.identity.name,
    customers: plan.identity.customers,
    market: plan.identity.market,
    language: plan.identity.language,
    positioning: plan.identity.positioning,
    style: plan.identity.style,
    delivery_area: plan.commerce.delivery_area,
    quantity_limit: plan.plan.quantity_limit?.toString() ?? "",
  });
  const [rows, setRows] = useState(() => plan.plan.categories.map(toRow));
  const [open, setOpen] = useState(false); // every detail, to change it
  const [changed, setChanged] = useState(false);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [request, setRequest] = useState("");
  const currency = plan.plan.currency;

  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [problems]);

  function setRow(index: number, change: Partial<Row>) {
    setChanged(true);
    setRows(rows.map((row, i) => (i === index ? { ...row, ...change } : row)));
  }

  function check(): Record<string, string> {
    const found: Record<string, string> = {};
    for (const name of ["customers", "market", "language", "positioning", "delivery_area"] as const) {
      if (!about[name].trim()) found[name] = "This cannot be empty.";
    }
    if (about.quantity_limit.trim() && !(wholeNumber(about.quantity_limit) > 0)) {
      found.quantity_limit = "Enter a whole number, or leave this empty.";
    }
    rows.forEach((row, i) => {
      if (!row.name.trim()) found[`${i}.name`] = "Give this group a name.";
      if (!(wholeNumber(row.count) >= 1 && wholeNumber(row.count) <= 12)) {
        found[`${i}.count`] = "Enter a number from 1 to 12.";
      }
      if (!(minor(row.low) > 0)) found[`${i}.low`] = "Enter a price, like 12.50.";
      if (!(minor(row.high) > 0)) found[`${i}.high`] = "Enter a price, like 12.50.";
      for (const key of ["features", "terms"] as const) {
        const longest = key === "terms" ? 60 : 200;
        const parts = list(row[key]);
        if (parts.length > 6) found[`${i}.${key}`] = "Use at most 6.";
        if (parts.some((part) => part.length > longest)) found[`${i}.${key}`] = "Shorten these.";
      }
      if (list(row.terms).length === 0) found[`${i}.terms`] = "Add at least one search word.";
    });
    return found;
  }

  async function saveChanges(event: FormEvent) {
    event.preventDefault();
    const found = check();
    setProblems(found);
    if (Object.keys(found).length > 0) return;
    const { delivery_area, quantity_limit, ...identity } = about;
    const failed = await save({
      revision: plan.revision,
      identity,
      delivery_area,
      quantity_limit: quantity_limit.trim() ? Number(quantity_limit) : null,
      categories: rows.map((row) => ({
        name: row.name,
        count: Number(row.count),
        price_low_minor: minor(row.low),
        price_high_minor: minor(row.high),
        features: list(row.features),
        search_terms: list(row.terms),
      })),
    });
    if (!failed?.fields) return;
    const short: Record<string, string> = { price_low_minor: "low", price_high_minor: "high", search_terms: "terms" };
    setProblems(
      Object.fromEntries(
        Object.entries(failed.fields).map(([field, text]) => {
          const [, index, name] = /^categories\.(\d+)\.(\w+)/.exec(field) ?? [];
          return name ? [`${index}.${short[name] ?? name}`, text] : [field.replace("identity.", ""), text];
        }),
      ),
    );
  }

  function field(
    key: string,
    label: string,
    value: string,
    change: (value: string) => void,
    options: { hint?: string; long?: boolean; max?: number; number?: "numeric" | "decimal" } = {},
  ) {
    const id = `plan-${key}`;
    const described = [options.hint && `${id}-hint`, problems[key] && `${id}-problem`];
    const shared = {
      id,
      value,
      maxLength: options.max ?? 200,
      "aria-invalid": Boolean(problems[key]),
      "aria-describedby": described.filter(Boolean).join(" ") || undefined,
      onChange: (event: { target: { value: string } }) => {
        setChanged(true);
        change(event.target.value);
      },
    };
    return (
      <div className="field">
        <label htmlFor={id}>
          {label}
          {plan.kept.includes(key) && <span className="tag good">Changed by you</span>}
        </label>
        {options.hint && <p id={`${id}-hint`} className="hint">{options.hint}</p>}
        {options.long ? (
          <textarea rows={3} {...shared} />
        ) : (
          <input autoComplete="off" inputMode={options.number} {...shared} />
        )}
        {problems[key] && <p id={`${id}-problem`} className="problem">{problems[key]}</p>}
      </div>
    );
  }

  const set = (name: keyof typeof about) => (value: string) => setAbout({ ...about, [name]: value });
  const total = rows.reduce((sum, row) => sum + (wholeNumber(row.count) || 0), 0);

  return (
    <>
      <div role="status">
        {plan.confirmed_at && !changed && (
          <p className="success">
            <strong>Your plan is confirmed.</strong> Next, <Link href={brandPage}>review your brand</Link>.
            If you change the plan, confirm it again.
          </p>
        )}
      </div>
      {!open && (
        <section className="answer" aria-labelledby="plan-short">
          <h2 id="plan-short">Here is your plan</h2>
          <p>{plan.identity.positioning}</p>
          <dl className="kv">
            {plan.identity.name && <div><dt>Name</dt><dd>{plan.identity.name}</dd></div>}
            <div><dt>Customers</dt><dd>{plan.identity.customers}</dd></div>
            <div><dt>They live in</dt><dd>{plan.commerce.delivery_area}</dd></div>
            <div>
              <dt>Products</dt>
              <dd>
                <ul>
                  {plan.plan.categories.map((one) => (
                    <li key={one.name}>
                      {one.count} × {one.name}, {priced(one.price_low_minor, currency)} to {priced(one.price_high_minor, currency)}
                    </li>
                  ))}
                </ul>
              </dd>
            </div>
          </dl>
          {photos > 0 && <p>{photos === 1 ? "Your photo becomes your product." : `Your ${photos} photos become your products.`}</p>}
          <div className="actions">
            {!plan.confirmed_at && (
              <button type="button" disabled={busy} onClick={() => void confirm()}>{busy ? "Confirming…" : "Confirm this plan"}</button>
            )}
            <button type="button" className="quiet" onClick={() => setOpen(true)}>Change the details</button>
          </div>
        </section>
      )}
      {open && <form ref={form} className="plan-grid" onSubmit={saveChanges} noValidate>
        <section className="card">
          <h2>Your business</h2>
          <p className="hint">The AI suggested this from your words. Change what is wrong. What you change stays, also in a new plan.</p>
          {field("name", "Name of your store", about.name, set("name"), { max: 80, hint: about.name ? undefined : "Empty: your brand gets a name." })}
          {field("customers", "Customers", about.customers, set("customers"), { long: true, max: 300 })}
          {field("positioning", "Why customers choose you", about.positioning, set("positioning"), { long: true, max: 300 })}
          <div className="pair">
            {field("market", "Market", about.market, set("market"))}
            {field("delivery_area", "Where customers live", about.delivery_area, set("delivery_area"))}
          </div>
          <div className="pair">
            {field("language", "Store language", about.language, set("language"), { max: 60 })}
            {field("style", "Style", about.style, set("style"), { max: 300 })}
          </div>
          {field("quantity_limit", "Most to buy of one product", about.quantity_limit, set("quantity_limit"), {
            hint: "Suppliers that ask for a larger first order are left out. Leave empty for no limit.",
            number: "numeric",
            max: 6,
          })}
        </section>

        <section className="card groups">
          <div className="field">
            <h2>Products to find {plan.kept.includes("categories") && <span className="tag good">Changed by you</span>}</h2>
            <p className="hint">Between 1 and 12 products in total. This plan has {total}.</p>
            {photos > 0 && (
              <p className="notice">
                <strong>{photos === 1 ? "Your photo becomes your product." : `Your ${photos} photos become your products.`}</strong> The AI
                looks for no others now. These groups count only if you let it look for more later.
              </p>
            )}
            {problems.categories && <p className="problem" role="alert">{problems.categories}</p>}
          </div>
          {rows.map((row, i) => (
            <fieldset key={row.key} className="category">
              <legend className="hidden-label">Product group {i + 1}</legend>
              <div className="pair">
                {field(`${i}.name`, "Product group", row.name, (name) => setRow(i, { name }), { max: 60 })}
                {field(`${i}.count`, "How many products", row.count, (count) => setRow(i, { count }), { number: "numeric", max: 2 })}
              </div>
              <div className="pair">
                {field(`${i}.low`, `Lowest price (${currency})`, row.low, (low) => setRow(i, { low }), { number: "decimal", max: 9 })}
                {field(`${i}.high`, `Highest price (${currency})`, row.high, (high) => setRow(i, { high }), { number: "decimal", max: 9 })}
              </div>
              {field(`${i}.features`, "Important features", row.features, (features) => setRow(i, { features }), { hint: "Separate them with commas.", max: 1300 })}
              {field(`${i}.terms`, "Search words", row.terms, (terms) => setRow(i, { terms }), { hint: "Used to look for products. Separate them with commas.", max: 400 })}
              {rows.length > 1 && (
                <button
                  type="button"
                  className="quiet"
                  onClick={() => {
                    setChanged(true);
                    setProblems({});
                    setRows(rows.filter((_, index) => index !== i));
                  }}
                >
                  Remove {row.name || "this group"}
                </button>
              )}
            </fieldset>
          ))}
          {rows.length < 6 && (
            <button
              type="button"
              className="quiet"
              onClick={() => {
                setChanged(true);
                const empty = { name: "", count: "1", low: "", high: "", features: "", terms: "" };
                setRows([...rows, { key: nextKey.current++, ...empty }]);
              }}
            >
              Add a product group
            </button>
          )}
        </section>

        {(plan.assumptions.length > 0 || plan.commerce.unsupported.length > 0) && (
          <section className="card">
            {plan.assumptions.length > 0 && (
              <div className="field">
                <h2>What was assumed</h2>
                <ul className="plain">{plan.assumptions.map((text) => <li key={text}>{text}</li>)}</ul>
              </div>
            )}
            <div className="field">
              <h2>What your store cannot do yet</h2>
              <ul className="plain">{plan.commerce.unsupported.map((text) => <li key={text}>{text}</li>)}</ul>
            </div>
          </section>
        )}

        <div className="finish end stays">
          {changed ? (
            <>
              <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
              <p className="hint">Save your changes before you confirm.</p>
            </>
          ) : (
            <button type="button" className="quiet" onClick={() => setOpen(false)}>Close the details</button>
          )}
        </div>
      </form>}
      {!open && children}
      {canAskForChange && !open && (
        <Composer
          id="change"
          label="Or ask for a different plan"
          placeholder="Or say what should be different"
          hint="For example: fewer products, and lower prices."
          button="Ask for this change"
          max={500}
          value={request}
          change={setRequest}
          send={() => void askForChange(request)}
          busy={busy}
          closed={request.trim().length < 3}
        />
      )}
    </>
  );
}
