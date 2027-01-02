import Link from "next/link";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import { Logo } from "@/components/Logo";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import type { Language } from "@/lib/language";

/** The line above pages without a menu: the logo, light or dark, and the language where there is a choice. */
export function PageTop({ language, languages }: { language?: Language; languages?: Language[] }) {
  return (
    <header className="bar page-top">
      <Link href="/" className="home-link">
        <Logo />
      </Link>
      <div className="who">
        {language && languages && <LanguageSwitch language={language} languages={languages} />}
        <ThemeSwitch />
      </div>
    </header>
  );
}
