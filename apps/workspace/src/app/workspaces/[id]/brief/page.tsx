import type { Metadata } from "next";
import Link from "next/link";
import { isUnfinished, type Brief, type Job } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { BriefForm } from "./BriefForm";

export const metadata: Metadata = { title: "Brief" };

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [brief, jobs] = await Promise.all([
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
  ]);
  return (
    <main className="page brief-page">
      <div className="brief-layout">
        <div className="glow brief-side">
          <h1>Brief</h1>
          <p>Tell us about your business. Specific details lead to a better brand and better products.</p>
          <ol aria-hidden="true">
            <li>Your idea</li>
            <li>Optional details</li>
          </ol>
        </div>
        <div>
          {isUnfinished(jobs[0]) && (
            <p className="success locked">
              <strong>Your brief is being used right now.</strong> To change it, first cancel the
              work on your <Link href={`${path}/generate`}>business plan</Link>.
            </p>
          )}
          <BriefForm path={path} brief={brief} locked={isUnfinished(jobs[0])} />
        </div>
      </div>
    </main>
  );
}
