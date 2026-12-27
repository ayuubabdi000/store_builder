import Link from "next/link";
import { browse, chosenSort, filterKey, filterValues, SORTS } from "@/lib/catalog";
import type { Product, Query } from "@/lib/catalog";
import { config, type Filter } from "@/lib/config";
import { t } from "@/lib/text";
import { ProductGrid } from "./ProductCard";

const TITLES: Partial<Record<Filter["kind"], string>> = { category: t.category, price: t.price };

const has = (value: string | string[] | undefined, one: string) =>
  Array.isArray(value) ? value.includes(one) : value === one;
const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

/** Products with filters and sorting. A plain form, so it works before any script has loaded. */
export function Browse({
  products,
  query,
  address,
}: {
  products: Product[];
  query: Query;
  address: string;
}) {
  // A filter with one possible answer does not help anyone.
  const filters = config.catalog.filters.filter(
    (filter) => filter.kind === "price" || filterValues(filter, products).length > 1,
  );
  const sort = chosenSort(query, config.catalog.default_sort);
  const found = browse(products, filters, query, sort);
  const keys = [...filters.map(filterKey), "min", "max"];
  const used = keys.some((key) => first(query[key]));

  return (
    <div className="browse">
      <form action={address} className="filters" aria-label={t.filterAndSort} key={JSON.stringify(query)}>
        <label className="field">
          {t.sortBy}
          <select name="sort" defaultValue={sort}>
            {(Object.keys(SORTS) as (keyof typeof SORTS)[]).map((value) => (
              <option key={value} value={value}>
                {t.sorts[value]}
              </option>
            ))}
          </select>
        </label>
        <details open={used}>
          <summary>{t.filters}{used ? ` (${t.inUse})` : ""}</summary>
          {filters.map((filter) => {
            const key = filterKey(filter);
            return (
              <fieldset key={key}>
                <legend>{TITLES[filter.kind] ?? filter.name}</legend>
                {filter.kind === "price" ? (
                  <div className="range">
                    {(["min", "max"] as const).map((name) => (
                      <label key={name} className="field">
                        {name === "min" ? t.from : t.to} ({config.commerce.currency})
                        <input
                          name={name}
                          type="number"
                          min={0}
                          step="any"
                          inputMode="decimal"
                          defaultValue={first(query[name])}
                        />
                      </label>
                    ))}
                  </div>
                ) : (
                  filterValues(filter, products).map((value) => (
                    <label key={value} className="tick">
                      <input
                        type="checkbox"
                        name={key}
                        value={value}
                        defaultChecked={has(query[key], value)}
                      />
                      {value}
                    </label>
                  ))
                )}
              </fieldset>
            );
          })}
        </details>
        <button type="submit" className="button">
          {t.show}
        </button>
        {used && <Link href={address}>{t.clear}</Link>}
      </form>
      <section aria-label={t.productList}>
        <p role="status">
          {t.products(found.length)}
        </p>
        {found.length > 0 ? (
          <ProductGrid products={found} />
        ) : (
          <div className="empty">
            <h2>{used ? t.noMatch : t.nothingYet}</h2>
            <p>
              {used ? (
                <Link href={address}>{t.clearThe}</Link>
              ) : (
                <Link href="/products">{t.seeAll}</Link>
              )}
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
