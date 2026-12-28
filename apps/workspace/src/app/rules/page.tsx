import type { Metadata } from "next";
import { ColoredSide } from "@/components/ColoredSide";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import type { InBoth } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { read } from "@/lib/session";

type PublicRules = { changed_at: string | null; rules: { name: InBoth; text: InBoth }[] };

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.rules.title });

/** What may not be sold. Anyone can read it before they begin. */
export default async function RulesPage() {
  const { language, languages, t } = await thisLanguage();
  const { changed_at, rules } = await read<PublicRules>("/rules");
  return (
    <div className="legal" lang={language}>
      <ColoredSide more={<LanguageSwitch language={language} languages={languages} />} />
      <main className="page slim">
        <h1>{t.rules.title}</h1>
        {changed_at && <p className="hint">{fill(t.legal.version, { date: dayIn(language, changed_at) })}</p>}
        <p>{t.rules.lead}</p>
        {rules.map(({ name, text }) => (
          <section key={name.en}>
            <h2>{name[language]}</h2>
            <p>{text[language]}</p>
          </section>
        ))}
        <p>{t.rules.mistake}</p>
      </main>
    </div>
  );
}
