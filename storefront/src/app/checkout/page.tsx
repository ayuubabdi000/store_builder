import type { Metadata } from "next";
import { CheckoutForm } from "./CheckoutForm";

export const metadata: Metadata = { title: "Test order" };

export default function CheckoutPage() {
  return (
    <div className="wide section">
      <CheckoutForm />
    </div>
  );
}
