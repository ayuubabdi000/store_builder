import type { Metadata } from "next";
import Link from "next/link";
import { OtherWay } from "@/components/OtherWay";
import { RuleNotes } from "@/components/RuleNotes";
import { isUnfinished, type Brief, type Job, type PhotoDrafts, type RuleQuestion, type Workspace } from "@/lib/api";
import { load, loadIfPossible, requireUser } from "@/lib/session";
import { BriefForm } from "./BriefForm";
import { IdeaPhotos } from "./IdeaPhotos";

export const metadata: Metadata = { title: "Brief" };

export default async function BriefPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [brief, jobs, questions, workspace, photos] = await Promise.all([
    load<Brief>(`${path}/brief`),
    load<Job[]>(`${path}/jobs`),
    loadIfPossible<RuleQuestion[]>(`${path}/reviews`),
    load<Workspace>(path),
    load<PhotoDrafts>(`${path}/photo-drafts`),
  ]);
  const begins = workspace.way === "idea" && workspace.store_status === "draft";
  return (
    <main className="page brief-page">
      <div className="brief-layout">
        <div className="brief-side">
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
          <BriefForm path={path} brief={brief} locked={isUnfinished(jobs[0])} photos={begins && jobs.length === 0 ? <IdeaPhotos path={path} first={photos} /> : undefined} />
          {begins && !isUnfinished(jobs[0]) && <OtherWay path={path} to="own" />}
        </div>
      </div>
    </main>
  );
}
