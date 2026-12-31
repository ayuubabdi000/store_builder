import type { Metadata } from "next";
import { AccountSide } from "@/components/AccountSide";
import { thisLanguage } from "@/lib/here";
import { StopWork } from "./StopWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.stopEmails.title, robots: "noindex" });

/** Where "Do not send me these emails any more" leads. It needs no signing in. */
export default async function StopPage() {
  const { language, languages } = await thisLanguage();
  return (
    <main className="split" lang={language}>
      <AccountSide language={language} languages={languages} />
      <StopWork language={language} />
    </main>
  );
}
