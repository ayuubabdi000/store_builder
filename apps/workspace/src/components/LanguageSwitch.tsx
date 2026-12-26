"use client";

import { useRouter } from "next/navigation";
import { callApi } from "@/lib/api";
import { NAMES, rememberLanguage, textsFor, type Language } from "@/lib/language";

type Props = { language: Language; languages: Language[]; signedIn?: boolean };

/** Nothing is shown while there is only one language. */
export function LanguageSwitch({ language, languages, signedIn }: Props) {
  const router = useRouter();
  if (languages.length < 2) return null;

  async function choose(next: Language) {
    rememberLanguage(next);
    // Our messages use the same language. If this fails, the page still changes.
    if (signedIn) await callApi("PATCH", "/account", { language: next });
    router.refresh();
  }

  return (
    <div className="switch words" role="group" aria-label={textsFor(language).language}>
      {languages.map((one) => (
        <button key={one} type="button" lang={one} aria-pressed={one === language} onClick={() => choose(one)}>
          {NAMES[one]}
        </button>
      ))}
    </div>
  );
}
