import type { Metadata } from "next";
import Link from "next/link";
import type { Newsletters, Reader } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { NewsWork } from "./NewsWork";

export const metadata: Metadata = { title: "Newsletter" };

/** Exists only once newsletters are open, and this store may send them (013, FR-1234). */
export default async function NewslettersPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [news, readers] = await Promise.all([load<Newsletters>(`${path}/newsletters`), load<Reader[]>(`${path}/readers`)]);
  return (
    <main className="page products-page slim">
      <Link className="back" href={`${path}/emails`}>Your emails</Link>
      <h1>Newsletter</h1>
      <p>For shoppers who asked for it when they ordered, and said yes once more by email. Each one can stop it with one press.</p>
      <NewsWork path={path} first={news} firstReaders={readers} />
    </main>
  );
}
