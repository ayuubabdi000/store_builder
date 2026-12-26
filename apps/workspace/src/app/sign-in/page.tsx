import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { AccountForm } from "@/components/AccountForm";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { findUser } from "@/lib/session";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.signIn.title });

export default async function SignInPage() {
  if (await findUser()) redirect("/workspaces");
  const { language, languages } = await thisLanguage();
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <AccountForm mode="sign-in" language={language} />
    </main>
  );
}
