import type { Metadata } from "next";
import type { MailChoices } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { ChoicesWork } from "./ChoicesWork";

export const metadata: Metadata = { title: "Your emails" };

export default async function EmailsPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const choices = await load<MailChoices>(`${path}/emails`);
  return (
    <main className="page products-page slim">
      <h1>Your emails</h1>
      <p>Choose what we write to you about this store. We write to <strong className="address">{user.email}</strong>, and never to anybody else about it.</p>
      <ChoicesWork path={path} first={choices} />
    </main>
  );
}
