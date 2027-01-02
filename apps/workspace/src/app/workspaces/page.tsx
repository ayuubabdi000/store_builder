import type { Metadata } from "next";
import Link from "next/link";
import { Frame } from "@/components/Frame";
import { Question } from "@/components/Question";
import type { WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { load, requireUser } from "@/lib/session";
import { nextPage } from "@/lib/steps";
import { date } from "@/lib/texts";

export const metadata: Metadata = { title: "Your stores" };

const progress = (store: WorkspaceListItem) => {
  if (store.delete_at) return `Deleted on ${date(store.delete_at)}`;
  if (store.closed_for.length > 0) return "Offline";
  if (store.server_lost) return "Cannot be opened now";
  if (store.store_status === "live") return "Online";
  if (store.store_status !== "draft") return "Store created";
  if (store.way === "own") return "Not finished yet";
  return store.brief_submitted ? "Brief submitted" : "Brief not finished";
};

export default async function WorkspacesPage() {
  const user = await requireUser();
  const stores = await load<WorkspaceListItem[]>("/workspaces");
  const { language } = await thisLanguage();
  // Whoever has stores already comes for them, and not for another one.
  const Mine = stores.length === 0 ? "h2" : "h1";
  const another = (
    <div className="glow hero compact" id="new">
      <main>
        <Question signedIn hasStores={stores.length > 0} />
      </main>
    </div>
  );
  return (
    <Frame user={user} stores={stores} language={language}>
      {stores.length === 0 && another}
      <section className="page" aria-labelledby="stores">
        <Mine id="stores" className="big">Your stores</Mine>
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
                <span className="store-state">
                  {store.helps && <span className="tag">You help here</span>}
                  <span className={progress(store) === "Online" ? "tag good" : "tag"}>{progress(store)}</span>
                  <time className="hint" dateTime={store.created_at}>{date(store.created_at)}</time>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
      {stores.length > 0 && another}
    </Frame>
  );
}
