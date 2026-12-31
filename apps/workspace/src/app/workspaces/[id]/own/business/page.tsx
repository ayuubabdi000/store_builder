import type { Metadata } from "next";
import type { OwnStore, StoreState } from "@/lib/api";
import { OtherWay } from "@/components/OtherWay";
import { PlanNeeded } from "@/components/PlanNeeded";
import { load, requireUser } from "@/lib/session";
import { OwnSteps } from "../OwnSteps";
import { BusinessForm } from "./BusinessForm";

export const metadata: Metadata = { title: "Your business" };

export default async function BusinessPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [own, store] = await Promise.all([load<OwnStore>(`${path}/own`), load<StoreState>(`${path}/store`)]);
  return (
    <main className="page products-page slim">
      <OwnSteps now={1} />
      <h1>Your business</h1>
      <p className="lead">Shoppers see this. You can change it whenever you like.</p>
      {own.needs_plan && <PlanNeeded />}
      <BusinessForm path={path} first={own} hasStore={store.created} />
      {!store.created && <OtherWay path={path} to="idea" />}
    </main>
  );
}
