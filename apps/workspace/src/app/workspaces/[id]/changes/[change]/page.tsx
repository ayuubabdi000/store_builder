import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { StoreChange } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ReviewWork } from "./ReviewWork";

export const metadata: Metadata = { title: "Look at a change" };

type Props = { params: Promise<{ id: string; change: string }> };

export default async function ChangePage({ params }: Props) {
  const user = await requireUser();
  const { id, change } = await params;
  const path = `/workspaces/${encodeURIComponent(id)}`;
  const found = await load<StoreChange>(`${path}/changes/${encodeURIComponent(change)}`);
  return (
    <>
      <TopBar user={user} />
      <main className="page products-page">
        <Link href={`${path}/edit`} className="back">
          Your changes
        </Link>
        <h1>{found.request}</h1>
        <ReviewWork path={path} first={found} />
      </main>
    </>
  );
}
