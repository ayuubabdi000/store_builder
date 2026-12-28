import type { Metadata } from "next";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { findUser, loadIfPossible } from "@/lib/session";
import { InvitationWork } from "./InvitationWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.helper.title });

/** Where an invitation to help leads. The secret part comes after #, which only the browser sees. */
export default async function HelperPage() {
  const { language, languages } = await thisLanguage();
  const [user, options] = await Promise.all([findUser(), loadIfPossible<{ terms: string | null }>("/auth/options")]);
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <InvitationWork language={language} email={user?.email ?? null} terms={options?.terms ?? null} />
    </main>
  );
}
