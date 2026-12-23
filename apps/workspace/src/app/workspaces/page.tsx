import type { Metadata } from "next";
import Link from "next/link";
import { TopBar } from "@/components/TopBar";
import type { WorkspaceListItem } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { NewStoreForm } from "./NewStoreForm";

export const metadata: Metadata = { title: "Your stores" };

export default async function WorkspacesPage() {
  const user = await requireUser();
  const stores = await load<WorkspaceListItem[]>("/workspaces");
  return (
    <>
      <TopBar user={user} />
      <main className="page">
        <h1>Your stores</h1>
        {stores.length === 0 ? (
          <p>You have no stores yet. Create your first one below.</p>
        ) : (
          <ul className="stores">
            {stores.map((store) => (
              <li key={store.id}>
                <Link href={`/workspaces/${store.id}/brief`}>{store.name}</Link>
                <span>{store.brief_submitted ? "Brief submitted" : "Brief not finished"}</span>
              </li>
            ))}
          </ul>
        )}
        <NewStoreForm />
      </main>
    </>
  );
}
