import { ColoredSide } from "@/components/ColoredSide";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { textsFor, type Language } from "@/lib/language";

/** The colored half of the pages for signing in, with the choice of language. */
export function AccountSide({ language, languages }: { language: Language; languages: Language[] }) {
  const t = textsFor(language).side;
  return (
    <ColoredSide more={<LanguageSwitch language={language} languages={languages} />}>
      <p className="welcome-title">{t.title}</p>
      <ol>
        {t.steps.map(([title, what]) => (
          <li key={title}>
            <strong>{title}</strong>
            <span>{what}</span>
          </li>
        ))}
      </ol>
    </ColoredSide>
  );
}
