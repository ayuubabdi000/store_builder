"use client";

/**
 * The shopper's cart. Store Builder keeps it and calculates every price, at the store's own address.
 * Only the shopper's browser talks to it: the key of the cart is in a cookie that no code can read.
 */

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { Product } from "./catalog";
import { language, t } from "./text";

export const MOST_OF_ONE = 20;

export type CartLine = {
  product_id: string;
  variant_id: string | null;
  slug: string;
  name: string;
  label: string;
  image: Product["image"];
  unit_price_minor: number;
  usual_unit_minor?: number | null; // before it was lowered
  quantity: number;
  line_total_minor: number;
  available: boolean;
  left?: number | null; // how many there are, if fewer than the shopper wants
};
export type Cart = {
  items: CartLine[];
  count: number;
  currency: string;
  total_minor: number;
  goods_minor?: number; // before the discount of the code
  discount_minor?: number;
  code?: string | null;
  code_trouble?: string | null; // why the code does not count
  code_missing_minor?: number | null;
  can_order: boolean;
  price_check: string;
  /** Only in a store with real orders. */
  delivery_from_minor?: number | null;
  delivery_to_minor?: number | null; // of the dearest area
  collect?: boolean;
};
export type Order = {
  number: number;
  is_test: boolean;
  currency: string;
  items: {
    product_name: string;
    variant_label: string;
    unit_price_minor: number;
    quantity: number;
    line_total_minor: number;
  }[];
  code?: string | null;
  discount_minor?: number;
  total_minor: number;
};
export type Problem = { code: string; text: string; fields: Record<string, string> };
type Answer<T> = { data: T; problem: null } | { data: null; problem: Problem };

const EMPTY: Cart = {
  items: [],
  count: 0,
  currency: "",
  total_minor: 0,
  can_order: false,
  price_check: "empty",
};
const UNREACHABLE: Problem = {
  code: "unreachable",
  text: t.problems.unreachable!,
  fields: {},
};

async function ask<T>(method: string, path: string, body?: unknown): Promise<Answer<T>> {
  try {
    const response = await fetch(`/shop-api/${path}`, {
      method,
      cache: "no-store",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const content = await response.json();
    if (response.ok) return { data: content as T, problem: null };
    const { code, message, next_action, fields } = content.error;
    // The answers are in English. Another language has its own words for each code.
    const text = language === "en" ? `${message} ${next_action}` : (t.problems[code] ?? t.brokenText);
    return { data: null, problem: { code, text, fields: fields ?? {} } };
  } catch {
    return { data: null, problem: UNREACHABLE };
  }
}

type Shared = {
  cart: Cart;
  /** "preview" while the store is not published, because nobody can order there. */
  state: "loading" | "open" | "preview" | "away";
  busy: boolean;
  problem: Problem | null;
  add: (product: Product, variantId: string | null, quantity: number) => Promise<boolean>;
  change: (line: CartLine, quantity: number) => Promise<boolean>;
  remove: (line: CartLine) => Promise<boolean>;
  takeCode: (word: string) => Promise<boolean>;
  dropCode: () => Promise<boolean>;
  order: (name: string, email: string) => Promise<Answer<Order>>;
};

const Context = createContext<Shared | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState(EMPTY);
  const [state, setState] = useState<Shared["state"]>("loading");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [waiting, setWaiting] = useState(0);
  const last = useRef<Promise<unknown>>(Promise.resolve());

  /** One request after another, so that an early answer never replaces a later one. */
  const inTurn = useCallback(async <T,>(work: () => Promise<T>): Promise<T> => {
    setWaiting((count) => count + 1);
    const mine = last.current.then(work);
    last.current = mine;
    const done = await mine;
    setWaiting((count) => count - 1);
    return done;
  }, []);

  const refresh = useCallback(async () => {
    const found = await ask<Cart>("GET", "cart");
    if (found.data) setCart(found.data);
    setState(found.data ? "open" : found.problem.code === "preview" ? "preview" : "away");
  }, []);

  useEffect(() => {
    void inTurn(refresh);
  }, [inTurn, refresh]);

  const save = (method: string, path: string, body?: unknown) =>
    inTurn(async () => {
      const saved = await ask<Cart>(method, path, body);
      setProblem(saved.problem);
      if (saved.data) {
        setCart(saved.data);
        setState("open");
      } else await refresh();
      return saved.data !== null;
    });

  const put = (product_id: string, variant_id: string | null, quantity: number, add: boolean) =>
    save("PUT", "cart/items", { product_id, variant_id, quantity, add });

  const shared: Shared = {
    cart,
    state,
    busy: waiting > 0,
    problem,
    add: (product, variantId, quantity) => put(product.id, variantId, quantity, true),
    change: (line, quantity) => put(line.product_id, line.variant_id, quantity, false),
    remove: (line) => {
      const which = new URLSearchParams({ product_id: line.product_id });
      if (line.variant_id) which.set("variant_id", line.variant_id);
      return save("DELETE", `cart/items?${which}`);
    },
    takeCode: (word) => save("PUT", "cart/code", { word }),
    dropCode: () => save("DELETE", "cart/code"),
    // The price check says which prices are on the screen. The totals are never sent.
    order: (name, email) =>
      inTurn(async () => {
        const placed = await ask<Order>("POST", "orders", { name, email, price_check: cart.price_check });
        // A mistyped name must not quietly bring new prices. They are only shown with a reason.
        if (placed.data || Object.keys(placed.problem.fields).length === 0) await refresh();
        return placed;
      }),
  };
  return <Context value={shared}>{children}</Context>;
}

export function useCart(): Shared {
  const shared = useContext(Context);
  if (!shared) throw new Error("useCart needs CartProvider.");
  return shared;
}
