import { redirect } from "next/navigation";
import type { OwnStore } from "@/lib/api";
import { load, requireUser } from "@/lib/session";

/** Leads an owner who sells already to the first step that is not finished (012, FR-1105). */
export default async function OwnPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  redirect(`${path}/own/${(await load<OwnStore>(`${path}/own`)).next}`);
}
