import type { Metadata } from "next";
import { LegalPage } from "@/components/LegalPage";
import { thisLanguage } from "@/lib/here";
import { terms } from "@/texts/legal";

export const generateMetadata = async (): Promise<Metadata> => ({ title: terms[(await thisLanguage()).language].title });

export default function TermsPage() {
  return <LegalPage texts={terms} />;
}
