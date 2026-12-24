import type { Metadata } from "next";
import Link from "next/link";
import { IdeaBox } from "@/components/IdeaBox";
import { TopBar } from "@/components/TopBar";
import type { WorkspaceListItem } from "@/lib/api";
import { load, requireUser } from "@/lib/session";

export const metadata: Metadata = { title: "Your stores" };

const nextPage = (store: WorkspaceListItem) => {
  if (store.store_status !== "draft") return "preview";
  return store.brief_submitted ? "generate" : "brief";
};

const progress = (store: WorkspaceListItem) => {
  if (store.store_status === "live") return "Online";
  if (store.store_status !== "draft") return "Store created";
  return store.brief_submitted ? "Brief submitted" : "Brief not finished";
};

export default async function WorkspacesPage() {
  const user = await requireUser();
  const stores = await load<WorkspaceListItem[]>("/workspaces");
  return (
    <>
      <div className="glow hero compact">
        <TopBar user={user} />
        <main>
          <h1>What will you sell?</h1>
          <p>Describe your idea and give it a name. You can change the details later.</p>
          <IdeaBox signedIn />
        </main>
      </div>
      <section className="page" aria-labelledby="stores">
        <h2 id="stores" className="big">Your stores</h2>
        {stores.length === 0 ? (
          <p className="empty">Your stores will appear here. Create your first one above.</p>
        ) : (
          <ul className="stores">
            {stores.map((store) => (
              <li key={store.id}>
                <span className="cover" aria-hidden="true">
                  {[...store.name][0]?.toUpperCase()}
                </span>
                <Link href={`/workspaces/${store.id}/${nextPage(store)}`}>{store.name}</Link>
                <span className="hint">
                  {progress(store)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
