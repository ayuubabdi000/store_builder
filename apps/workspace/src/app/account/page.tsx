import type { Metadata } from "next";
import { Frame } from "@/components/Frame";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import type { Account, WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { load, requireUser } from "@/lib/session";
import { AccountWork } from "./AccountWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.account.title });

export default async function AccountPage() {
  const user = await requireUser();
  const [account, stores, { language, languages, t }] = await Promise.all([
    load<Account>("/account"),
    load<WorkspaceListItem[]>("/workspaces"),
    thisLanguage(),
  ]);
  return (
    <Frame user={user} stores={stores} language={language} title="Your account">
      <main className="page products-page slim" lang={language}>
        <div className="title-row">
          <h1>{t.account.title}</h1>
          <LanguageSwitch language={language} languages={languages} signedIn />
        </div>
        <p>
          <span className="address">{account.email}</span>,{" "}
          {fill(t.account.since, { date: dayIn(language, account.created_at) })}
        </p>
        <AccountWork
          account={account}
          language={language}
          deleteDay={account.delete_at && dayIn(language, account.delete_at)}
        />
      </main>
    </Frame>
  );
}
