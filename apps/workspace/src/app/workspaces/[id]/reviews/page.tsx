import type { Metadata } from "next";
import type { ProductReviews } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ReviewsWork } from "./ReviewsWork";

export const metadata: Metadata = { title: "Reviews" };

export default async function ReviewsPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const found = await load<ProductReviews>(`${path}/product-reviews`);
  return (
    <main className="page products-page slim">
      <h1>Reviews</h1>
      <p>
        Only people whose real order was delivered can write one, without their name. Shoppers see all of them, the good and the bad, and that is
        why they believe them. So nobody can remove or sort them here. You can answer each one, and report what is no fair review.
      </p>
      <ReviewsWork path={path} first={found} />
    </main>
  );
}
