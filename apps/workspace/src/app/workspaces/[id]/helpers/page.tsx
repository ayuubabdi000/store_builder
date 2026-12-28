import type { Metadata } from "next";
import type { Helpers } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { HelpersWork } from "./HelpersWork";

export const metadata: Metadata = { title: "Helpers" };

export default async function HelpersPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const helpers = await load<Helpers>(`${path}/helpers`);
  return (
    <main className="page products-page slim">
      <h1>Helpers</h1>
      <p>
        Let up to {helpers.most} people work in this store, each with an account of their own. Never share your password. Only you can change how
        shoppers pay, discounts, the look, and helpers, publish the store, or delete it.
      </p>
      <HelpersWork path={path} first={helpers} />
    </main>
  );
}
