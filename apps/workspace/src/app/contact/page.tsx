import type { Metadata } from "next";
import { ColoredSide } from "@/components/ColoredSide";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { thisLanguage } from "@/lib/here";
import { readOperator } from "@/lib/legal";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.legal.contact });

export default async function ContactPage() {
  const { language, languages, t } = await thisLanguage();
  const operator = readOperator(process.env);
  return (
    <div className="legal" lang={language}>
      <ColoredSide more={<LanguageSwitch language={language} languages={languages} />} />
      <main className="page slim">
        <h1>{t.legal.contact}</h1>
        {operator ? (
          <>
            <p>{t.legal.who}</p>
            <p>
              <strong>{operator.name}</strong>
              <br />
              {operator.country}
              <br />
              <a href={`mailto:${operator.email}`}>{operator.email}</a>
            </p>
            <p>{t.legal.stores}</p>
          </>
        ) : (
          <p>{t.legal.waiting}</p>
        )}
      </main>
    </div>
  );
}
