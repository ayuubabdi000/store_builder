"use client";

import { useCallback, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Stock, type StockLine } from "@/lib/api";
import { tellMenu } from "@/lib/steps";
import { date } from "@/lib/texts";
import { Pieces } from "./Pieces";

const MARKS: Partial<Record<StockLine["level"], string>> = { sold_out: "Sold out", low: "Almost sold out" };

export function StockWork({ path, first }: { path: string; first: Stock }) {
  const [stock, setStock] = useState(first);
  // Shown at the product, because the list can be long.
  const [news, setNews] = useState<{ product: string; error?: ApiError; said?: string } | null>(null);

  const [all, setAll] = useState(false); // every product shows its field
  const open = stock.products.flatMap((product) => product.lines).filter((line) => line.quantity === null).length;

  const save = useCallback(
    async (product_id: string, variant_id: string | null, name: string, quantity: number | null, seen: number | null) => {
      const result = await callApi<Stock>("PUT", `${path}/stock`, { product_id, variant_id, quantity, seen });
      const said = quantity === null ? `${name} is not counted any more.` : `Saved: ${name}, ${quantity === 1 ? "1 piece" : `${quantity} pieces`}.`;
      setNews(result.ok ? { product: product_id, said } : { product: product_id, error: result.error });
      // After a refusal, the page shows the number as it is now.
      const now = result.ok ? result : await callApi<Stock>("GET", `${path}/stock`);
      if (now.ok) setStock(now.data);
      if (!result.ok) tellMenu(); // an order may have sold the last piece
      return result;
    },
    [path],
  );

  const mark = (line: StockLine) => MARKS[line.level] && <span className="tag warn">{MARKS[line.level]}</span>;
  return (
    <>
    {open > 1 && !all && (
      <div className="actions">
        <button type="button" className="quiet" onClick={() => setAll(true)}>Count all products</button>
      </div>
    )}
    <ul className="rows">
        {stock.products.map((product) => {
          const here = news?.product === product.product_id ? news : null;
          const alone = product.lines[0]?.variant_id === null ? product.lines[0] : undefined;
          const field = (line: StockLine, name: string) => (
            <Line key={line.variant_id} name={name} line={line} product={product.product_id} all={all} save={save} />
          );
          return (
            <li key={product.product_id} className="row">
              <div className="named">
                <h2>{product.name}</h2>
                {alone && mark(alone)}
              </div>
              {alone
                ? field(alone, product.name)
                : product.lines.map((line) => (
                    <div key={line.variant_id} className="size">
                      <span className="named"><strong>{line.label}</strong>{mark(line)}</span>
                      {field(line, `${product.name}, ${line.label}`)}
                    </div>
                  ))}
              {product.lines.map((line) => line.changed && (
                <p key={`by-${line.variant_id}`} className="hint" suppressHydrationWarning>
                  {line.label && `${line.label}: `}changed by {line.changed.who} on {date(line.changed.at)}
                </p>
              ))}
              <div className="news-here" role="status">{here?.said}</div>
              {here?.error && <Notice error={here.error} />}
            </li>
          );
        })}
    </ul>
    </>
  );
}

type Save = (product: string, variant: string | null, name: string, quantity: number | null, seen: number | null) => ReturnType<typeof callApi<Stock>>;

function Line({ name, line, product, all, save }: { name: string; line: StockLine; product: string; all: boolean; save: Save }) {
  const mine = useCallback(
    (quantity: number | null, seen: number | null) => save(product, line.variant_id, name, quantity, seen),
    [save, product, line.variant_id, name],
  );
  return <Pieces name={name} line={line} all={all} save={mine} />;
}
