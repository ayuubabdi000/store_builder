import type { Metadata } from "next";
import { CartContents } from "@/components/cart/CartContents";
import { t } from "@/lib/text";

export const metadata: Metadata = { title: t.cart };

export default function CartPage() {
  return (
    <div className="wide section">
      <h1>{t.yourCart}</h1>
      <CartContents />
    </div>
  );
}
