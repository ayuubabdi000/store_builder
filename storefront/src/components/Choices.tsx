"use client";

import { useState } from "react";
import { AddToCart } from "@/components/cart/AddToCart";
import { Price, ProductPrice } from "@/components/Price";
import { canChoose, findVariant, isAvailable, price, type Product } from "@/lib/catalog";
import { t } from "@/lib/text";

/** The price, the choice of size, color, and so on, and the button that puts it in the cart. */
export function Choices({ product }: { product: Product }) {
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const variant = findVariant(product, chosen);
  const missing = product.options.filter((option) => !chosen[option.name]);
  const open = isAvailable(product);

  let message = t.available;
  if (!open) message = t.productUnavailable;
  else if (product.variants.length > 0 && missing.length > 0)
    message = t.choose(missing.map((option) => option.name));
  else if (product.variants.length > 0 && variant?.availability !== "available")
    message = t.choiceUnavailable;

  return (
    <div className="choices">
      <p className="price">
        {variant ? (
          <Price now={price(variant.price_minor, product.currency)} usual={variant.usual_minor} currency={product.currency} />
        ) : (
          <ProductPrice product={product} />
        )}
      </p>
      {product.options.map((option) => (
        <fieldset key={option.name}>
          <legend>{option.name}</legend>
          <div className="pills">
            {option.values.map((value) => {
              const possible = open && canChoose(product, chosen, option.name, value);
              return (
                <label key={value} className={possible ? "pill" : "pill gone"}>
                  <input
                    type="radio"
                    name={option.name}
                    value={value}
                    checked={chosen[option.name] === value}
                    onChange={() => setChosen({ ...chosen, [option.name]: value })}
                  />
                  {value}
                  {!possible && <span className="hidden"> ({t.notAvailable})</span>}
                </label>
              );
            })}
          </div>
        </fieldset>
      ))}
      <p role="status">{message}</p>
      <AddToCart
        product={product}
        variantId={variant?.id ?? null}
        ready={open && (product.variants.length === 0 || variant?.availability === "available")}
      />
    </div>
  );
}
