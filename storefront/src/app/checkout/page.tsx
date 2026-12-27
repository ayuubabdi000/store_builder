import type { Metadata } from "next";
import { t } from "@/lib/text";
import { CheckoutForm } from "./CheckoutForm";

export const metadata: Metadata = { title: t.testOrder };

export default function CheckoutPage() {
  return (
    <div className="wide section">
      <CheckoutForm />
    </div>
  );
}
