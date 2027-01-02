import type { Metadata } from "next";
import { StorePage } from "../../preview/StorePage";
import { OwnSteps } from "../OwnSteps";

export const metadata: Metadata = { title: "Look and publish" };

export default async function LookPage({ params }: { params: Promise<{ id: string }> }) {
  return <StorePage id={(await params).id} top={<OwnSteps now={4} />} />;
}
