import type { Metadata } from "next";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { loadIfPossible } from "@/lib/session";
import { LinkWork } from "./LinkWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.link.title });

/** Where the links in our messages lead. The secret part comes after #, which only the browser sees. */
export default async function LinkPage() {
  const { language, languages } = await thisLanguage();
  const options = await loadIfPossible<{ terms: string | null }>("/auth/options");
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <LinkWork language={language} terms={options?.terms} />
    </main>
  );
}
