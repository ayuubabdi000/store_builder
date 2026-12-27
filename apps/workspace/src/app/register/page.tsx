import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { AccountForm } from "@/components/AccountForm";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { findUser, loadIfPossible } from "@/lib/session";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.register.title });

export default async function RegisterPage() {
  if (await findUser()) redirect("/workspaces");
  const { language, languages } = await thisLanguage();
  const options = await loadIfPossible<{ by_invitation: boolean; open: boolean; terms: string | null }>("/auth/options");
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <AccountForm mode="register" language={language} byInvitation={options?.by_invitation} open={options?.open} terms={options?.terms} />
    </main>
  );
}
