import { ColoredSide } from "@/components/ColoredSide";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { legalState, readOperator } from "@/lib/legal";
import { LEGAL_VERSION, type LegalText } from "@/texts/legal";

const UNKNOWN = { name: "[…]", country: "[…]", email: "[…]" };

/** One legal text, or the word that it is not ready. `**` marks what must stand out. */
export async function LegalPage({ texts }: { texts: Record<"en" | "so", LegalText> }) {
  const { language, languages, t } = await thisLanguage();
  const state = legalState(process.env);
  const text = texts[language];
  const operator = readOperator(process.env) ?? UNKNOWN;
  return (
    <div className="legal" lang={language}>
      <ColoredSide more={<LanguageSwitch language={language} languages={languages} />} />
      <main className="page slim">
        <h1>{text.title}</h1>
        {state === "waiting" ? (
          <p>{t.legal.waiting}</p>
        ) : (
          <>
            {state === "draft" && <p className="notice"><strong>{t.legal.draft}</strong></p>}
            <p className="hint">{fill(t.legal.version, { date: dayIn(language, LEGAL_VERSION) })}</p>
            {text.parts.map(([title, words]) => (
              <section key={title}>
                <h2>{title}</h2>
                <p>
                  {fill(words, operator)
                    .split("**")
                    .map((part, index) => (index % 2 ? <strong key={index}>{part}</strong> : part))}
                </p>
              </section>
            ))}
          </>
        )}
      </main>
    </div>
  );
}
