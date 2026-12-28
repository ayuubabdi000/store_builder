import Link from "next/link";
import { thisLanguage } from "@/lib/here";
import { legalState, readOperator } from "@/lib/legal";

/** At the end of every page. What nobody has approved yet has no link. */
export async function LegalLinks() {
  const { language, t } = await thisLanguage();
  const state = legalState(process.env);
  return (
    <footer className="legal-links" lang={language}>
      <nav aria-label={t.legal.nav}>
        {state !== "waiting" && (
          <>
            <Link href="/privacy" prefetch={false}>{t.legal.privacy}</Link>
            <Link href="/terms" prefetch={false}>{t.legal.terms}</Link>
          </>
        )}
        <Link href="/rules" prefetch={false}>{t.rules.title}</Link>
        {(state !== "waiting" || readOperator(process.env)) && <Link href="/contact" prefetch={false}>{t.legal.contact}</Link>}
      </nav>
    </footer>
  );
}
