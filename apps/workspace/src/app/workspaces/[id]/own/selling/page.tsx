import type { Metadata } from "next";
import Link from "next/link";
import { Talk } from "@/components/Talk";
import type { Selling } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { Delivery } from "../../selling/Delivery";
import { Methods } from "../../selling/Methods";
import { OwnSteps } from "../OwnSteps";

export const metadata: Metadata = { title: "How you sell" };

/** The same records as on the page "Payment and delivery", so nothing is said twice. */
export default async function OwnSellingPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const selling = await load<Selling>(`${path}/selling`);
  const open = [
    selling.methods.length === 0 && "how shoppers pay you",
    selling.areas.length === 0 && !selling.collect.on && "where you deliver",
  ].filter(Boolean);
  return (
    <Talk path={path} step="brand" own>
      <OwnSteps now={3} />
      <h1>How you sell</h1>
      <p className="lead">Shoppers pay you directly. Upstoro never receives the money, and never asks for a card or a PIN.</p>
      <Methods path={path} selling={selling} />
      <Delivery path={path} selling={selling} />
      <p className="hint" role="status">
        {open.length > 0
          ? `You can do this later. Your store can go online for test orders now. Real orders wait until you say ${open.join(" and ")}.`
          : "Everything is there. A new store takes test orders first. You ask for real orders later, on the page “Payment and delivery”."}
      </p>
      <div className="finish">
        <Link className="pill light" href={`${path}/own/products`}>Back</Link>
        <Link className="pill" href={`${path}/own/look`}>{open.length > 0 ? "Later: look and publish" : "Next: look and publish"}</Link>
      </div>
    </Talk>
  );
}
