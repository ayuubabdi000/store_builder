"use client";

import { useState } from "react";
import { canChoose, findVariant, isAvailable, price, priceLabel, type Product } from "@/lib/catalog";

/** The price, and the choice of size, color, and so on. */
export function Choices({ product }: { product: Product }) {
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const variant = findVariant(product, chosen);
  const missing = product.options.filter((option) => !chosen[option.name]);
  const open = isAvailable(product);

  let message = "Available";
  if (!open) message = "This product is not available now.";
  else if (product.variants.length > 0 && missing.length > 0)
    message = `Choose ${missing.map((option) => option.name.toLowerCase()).join(" and ")}.`;
  else if (product.variants.length > 0 && variant?.availability !== "available")
    message = "This choice is not available. Please try another.";

  return (
    <div className="choices">
      <p className="price">
        {variant ? price(variant.price_minor, product.currency) : priceLabel(product)}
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
                  {!possible && <span className="hidden"> (not available)</span>}
                </label>
              );
            })}
          </div>
        </fieldset>
      ))}
      <p role="status">{message}</p>
    </div>
  );
}
