import type { Metadata } from "next";
import { CartContents } from "@/components/cart/CartContents";

export const metadata: Metadata = { title: "Cart" };

export default function CartPage() {
  return (
    <div className="wide section">
      <h1>Your cart</h1>
      <CartContents />
    </div>
  );
}
