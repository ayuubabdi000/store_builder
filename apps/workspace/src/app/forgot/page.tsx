import type { Metadata } from "next";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { loadIfPossible } from "@/lib/session";
import { ForgotForm } from "./ForgotForm";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.forgot.title });

export default async function ForgotPage() {
  const { language, languages } = await thisLanguage();
  const options = await loadIfPossible<{ mail: boolean }>("/auth/options");
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <ForgotForm language={language} mail={options?.mail ?? true} />
    </main>
  );
}
