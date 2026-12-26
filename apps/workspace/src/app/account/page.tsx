import type { Metadata } from "next";
import { Frame } from "@/components/Frame";
import type { Account, WorkspaceListItem } from "@/lib/api";
import { load, requireUser } from "@/lib/session";
import { date } from "@/lib/texts";
import { AccountWork } from "./AccountWork";

export const metadata: Metadata = { title: "Your account" };

export default async function AccountPage() {
  const user = await requireUser();
  const [account, stores] = await Promise.all([
    load<Account>("/account"),
    load<WorkspaceListItem[]>("/workspaces"),
  ]);
  return (
    <Frame user={user} stores={stores} title="Your account">
      <main className="page products-page slim">
        <h1>Your account</h1>
        <p>
          <span className="address">{account.email}</span>, since {date(account.created_at)}
        </p>
        <AccountWork deleteAt={account.delete_at} />
      </main>
    </Frame>
  );
}
