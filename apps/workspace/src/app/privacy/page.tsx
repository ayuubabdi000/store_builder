import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalPage";
import { thisLanguage } from "@/lib/here";
import { privacy } from "@/texts/legal";

export const generateMetadata = async (): Promise<Metadata> => ({ title: privacy[(await thisLanguage()).language].title });

export default function PrivacyPage() {
  return <LegalPage texts={privacy} />;
}
