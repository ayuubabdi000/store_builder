import type { Metadata } from "next";
import { StorePage } from "./StorePage";

export const metadata: Metadata = { title: "Your store" };

export default async function PreviewPage({ params }: { params: Promise<{ id: string }> }) {
  return <StorePage id={(await params).id} />;
}
