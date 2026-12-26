/** The language of this visit. For pages that are prepared on the server. */

import { cookies, headers } from "next/headers";
import { LANGUAGE_COOKIE, pickLanguage, readLanguages, textsFor } from "@/lib/language";

export async function thisLanguage() {
  const languages = readLanguages(process.env.LANGUAGES);
  const chosen = (await cookies()).get(LANGUAGE_COOKIE)?.value;
  const language = pickLanguage(languages, chosen, (await headers()).get("accept-language"));
  return { language, languages, t: textsFor(language) };
}
