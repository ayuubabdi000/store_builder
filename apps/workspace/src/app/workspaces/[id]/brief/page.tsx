import type { Metadata } from "next";
import Link from "next/link";
import { RuleNotes } from "@/components/RuleNotes";
import { isUnfinished, type Brief, type Job, type RuleQuestion } from "@/lib/api";
import { load, loadIfPossible, requireUser } from "@/lib/session";
import { BriefForm } from "./BriefForm";

export const metadata: Metadata = { title: "Brief" };

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [brief, jobs, questions] = await Promise.all([
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
    loadIfPossible<RuleQuestion[]>(`${path}/reviews`),
  ]);
  return (
    <main className="page brief-page">
      <div className="brief-layout">
        <div className="glow brief-side">
          <h1>Brief</h1>
          <p>Tell us about your business in your own words. One or two sentences are enough. The more you say, the better the suggestions.</p>
          <p>Some things may not be sold here. <Link href="/rules" prefetch={false}>Read our rules</Link> first.</p>
        </div>
        <div>
          {isUnfinished(jobs[0]) && (
            <p className="success locked">
              <strong>Your brief is being used right now.</strong> To change it, first cancel the
              work on your <Link href={`${path}/generate`}>business plan</Link>.
            </p>
          )}
          <RuleNotes path={path} first={questions} />
          <BriefForm path={path} brief={brief} locked={isUnfinished(jobs[0])} />
        </div>
      </div>
    </main>
  );
}
