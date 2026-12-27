import type { ReactNode } from "react";
import { Frame } from "@/components/Frame";
import type { StoreSteps, WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { load, loadIfPossible, requireUser } from "@/lib/session";

/** The menu around every page of one store. */
export default async function StoreLayout({ children, params }: { children: ReactNode; params: Promise<{ id: string }> }) {
  const user = await requireUser();
  const { id } = await params;
  const [stores, steps] = await Promise.all([
    load<WorkspaceListItem[]>("/workspaces"),
    loadIfPossible<StoreSteps>(`/workspaces/${encodeURIComponent(id)}/steps`),
  ]);
  const { language } = await thisLanguage();
  return (
    <Frame key={id} user={user} stores={stores} language={language} store={{ id, first: steps }}>
      {children}
    </Frame>
  );
}
